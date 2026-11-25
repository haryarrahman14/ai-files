"""Rooms and messages, and answering a question: retrieval, then the model's tokens as server-sent events."""

import json
import uuid
from collections.abc import AsyncIterator

from fastapi import HTTPException
from sqlalchemy import Row, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.chat.models import Message, Room
from app.features.chat.prompt import HISTORY, build_messages
from app.features.chat.retrieval import search
from app.features.chat.schemas import TITLE_CHARS
from app.platform.db import Session

FALLBACK = (
    "Sorry, I couldn't find the answer in our documents. Try asking in other words, or contact our team for more help."
)
PREVIEW_CHARS = 120


def short_title(question: str) -> str:
    title = " ".join(question.split())
    return title if len(title) <= TITLE_CHARS else title[: TITLE_CHARS - 1].rsplit(" ", 1)[0] + "…"


def _last_message_preview():
    return select(func.left(Message.content, PREVIEW_CHARS)).order_by(Message.created_at.desc()).limit(1)


async def get_room(session: AsyncSession, room_id: uuid.UUID) -> Room:
    room = await session.get(Room, room_id)
    if room is None:
        raise HTTPException(404, "Room not found.")
    return room


async def create_room(session: AsyncSession) -> dict:
    room = Room()
    session.add(room)
    await session.commit()
    await session.refresh(room)
    return {"id": room.id, "title": None, "preview": None, "updated_at": room.updated_at}


async def list_rooms(session: AsyncSession) -> list[Row]:
    preview = _last_message_preview().where(Message.room_id == Room.id).scalar_subquery()
    query = select(Room.id, Room.title, preview.label("preview"), Room.updated_at).order_by(Room.updated_at.desc())
    return list((await session.execute(query)).all())


async def rename_room(session: AsyncSession, room_id: uuid.UUID, title: str) -> dict:
    room = await get_room(session, room_id)
    room.title = title  # a set title is kept when the first question arrives
    await session.commit()
    preview = await session.scalar(_last_message_preview().where(Message.room_id == room_id))
    return {"id": room.id, "title": room.title, "preview": preview, "updated_at": room.updated_at}


async def delete_room(session: AsyncSession, room_id: uuid.UUID) -> None:
    if await session.scalar(delete(Room).where(Room.id == room_id).returning(Room.id)) is None:
        raise HTTPException(404, "Room not found.")
    await session.commit()  # its messages go with it (ON DELETE CASCADE)


async def list_messages(session: AsyncSession, room_id: uuid.UUID) -> list[Message]:
    await get_room(session, room_id)
    query = select(Message).where(Message.room_id == room_id).order_by(Message.created_at)
    return list((await session.scalars(query)).all())


async def ask(session: AsyncSession, llm, room_id: uuid.UUID, question: str) -> AsyncIterator[str]:
    """Everything before the first token: the room, the history, retrieval and the stored question. Returns the
    answer stream; a missing room (404) or an unreachable embedding server (503) fails here, before streaming."""
    room = await get_room(session, room_id)
    earlier = select(Message.role, Message.content).where(Message.room_id == room_id)
    history = [tuple(r) for r in (await session.execute(earlier.order_by(Message.created_at.desc()).limit(HISTORY)))]
    try:
        hits = await search(session, llm, question)
    except Exception:  # embedding server down or embedding model missing
        raise HTTPException(503, "The model server is not available.") from None

    session.add(Message(room_id=room_id, role="user", content=question))
    room.title = room.title or short_title(question)
    room.updated_at = func.now()
    await session.commit()

    # citations come from what retrieval found, never from what the model writes
    citations = list(
        {(h.source_id, h.page): {"source_id": str(h.source_id), "name": h.name, "page": h.page} for h in hits}.values()
    )
    chunks = [(h.name, h.text) for h in hits]
    return answer(room_id, question, chunks, history[::-1], citations, llm)


def sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def answer(room_id, question, chunks, history, citations, llm) -> AsyncIterator[str]:
    """token events, then one done event; the answer is stored before done is sent."""
    parts = []
    if chunks:
        async for token in llm.stream(build_messages(question, chunks, history)):
            parts.append(token)
            yield sse("token", token)
    else:  # nothing relevant was found: a fixed answer, and the model is not called
        parts.append(FALLBACK)
        yield sse("token", FALLBACK)

    async with Session() as session:  # the request's session is closed by the time the stream runs
        message = Message(room_id=room_id, role="assistant", content="".join(parts), citations=citations)
        session.add(message)
        await session.execute(update(Room).where(Room.id == room_id).values(updated_at=func.now()))
        await session.commit()
    yield sse("done", {"id": str(message.id), "grounded": bool(chunks), "citations": citations})
