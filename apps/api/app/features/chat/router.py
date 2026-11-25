"""Rooms and messages. An answer streams as server-sent events: token... then one done event."""

import json
import time
import uuid
from collections import Counter
from collections.abc import AsyncIterator
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.chat.models import Message, Room
from app.features.chat.prompt import HISTORY, build_messages
from app.features.chat.retrieval import search
from app.platform.config import settings
from app.platform.db import Session, get_session
from app.platform.llm import get_llm

router = APIRouter(prefix="/rooms", tags=["chat"])

FALLBACK = (
    "Maaf, saya belum menemukan jawabannya di dokumen kami. "
    "Silakan coba tanyakan dengan kata lain, atau hubungi tim kami untuk bantuan lebih lanjut."
)
TITLE_CHARS = 60
PREVIEW_CHARS = 120


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str | None
    preview: str | None
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    citations: list[dict]
    created_at: datetime


class Ask(BaseModel):
    content: str

    @field_validator("content")
    @classmethod
    def _sensible(cls, v: str) -> str:
        v = v.replace("\x00", "").strip()
        if not v:
            raise ValueError("must not be empty")
        if len(v) > settings.max_message_chars:
            raise ValueError(f"must be at most {settings.max_message_chars} characters")
        return v


class Rename(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=TITLE_CHARS)]


# ponytail: per-process counters, and behind a proxy every client shares its IP; move to Redis (and trust
# X-Forwarded-For from the proxy only) when there is more than one instance
_window = [0, Counter()]


def rate_limit(request: Request) -> None:
    """Fixed one-minute window per client IP."""
    minute = int(time.time() // 60)
    if _window[0] != minute:
        _window[:] = [minute, Counter()]
    ip = request.client.host if request.client else ""
    _window[1][ip] += 1
    if _window[1][ip] > settings.chat_rate_per_min:
        raise HTTPException(429, "Too many messages; wait a minute and try again.")


def short_title(question: str) -> str:
    title = " ".join(question.split())
    return title if len(title) <= TITLE_CHARS else title[: TITLE_CHARS - 1].rsplit(" ", 1)[0] + "…"


async def get_room(room_id: uuid.UUID, session: AsyncSession) -> Room:
    room = await session.get(Room, room_id)
    if room is None:
        raise HTTPException(404, "Room not found.")
    return room


@router.post("", status_code=201, response_model=RoomOut)
async def create_room(session: AsyncSession = Depends(get_session)):
    room = Room()
    session.add(room)
    await session.commit()
    await session.refresh(room)
    return {"id": room.id, "title": None, "preview": None, "updated_at": room.updated_at}


@router.get("", response_model=list[RoomOut])
async def list_rooms(session: AsyncSession = Depends(get_session)):
    preview = (
        select(func.left(Message.content, PREVIEW_CHARS))
        .where(Message.room_id == Room.id)
        .order_by(Message.created_at.desc())
        .limit(1)
        .scalar_subquery()
    )
    query = select(Room.id, Room.title, preview.label("preview"), Room.updated_at).order_by(Room.updated_at.desc())
    return (await session.execute(query)).all()


@router.patch("/{room_id}", response_model=RoomOut)
async def rename_room(room_id: uuid.UUID, body: Rename, session: AsyncSession = Depends(get_session)):
    room = await get_room(room_id, session)
    room.title = body.title  # a set title is kept when the first question arrives
    await session.commit()
    preview = select(func.left(Message.content, PREVIEW_CHARS)).where(Message.room_id == room_id)
    preview = await session.scalar(preview.order_by(Message.created_at.desc()).limit(1))
    return {"id": room.id, "title": room.title, "preview": preview, "updated_at": room.updated_at}


@router.delete("/{room_id}", status_code=204, response_class=Response)
async def delete_room(room_id: uuid.UUID, session: AsyncSession = Depends(get_session)) -> None:
    if await session.scalar(delete(Room).where(Room.id == room_id).returning(Room.id)) is None:
        raise HTTPException(404, "Room not found.")
    await session.commit()  # its messages go with it (ON DELETE CASCADE)


@router.get("/{room_id}/messages", response_model=list[MessageOut])
async def list_messages(room_id: uuid.UUID, session: AsyncSession = Depends(get_session)):
    await get_room(room_id, session)
    query = select(Message).where(Message.room_id == room_id).order_by(Message.created_at)
    return (await session.scalars(query)).all()


@router.post("/{room_id}/messages", dependencies=[Depends(rate_limit)])
async def ask(room_id: uuid.UUID, body: Ask, session: AsyncSession = Depends(get_session), llm=Depends(get_llm)):
    room = await get_room(room_id, session)
    earlier = select(Message.role, Message.content).where(Message.room_id == room_id)
    history = [tuple(r) for r in (await session.execute(earlier.order_by(Message.created_at.desc()).limit(HISTORY)))]
    try:
        hits = await search(session, llm, body.content)
    except Exception:  # embedding server down or embedding model missing
        raise HTTPException(503, "The model server is not available.") from None

    session.add(Message(room_id=room_id, role="user", content=body.content))
    room.title = room.title or short_title(body.content)
    room.updated_at = func.now()
    await session.commit()

    # citations come from what retrieval found, never from what the model writes
    citations = list(
        {(h.source_id, h.page): {"source_id": str(h.source_id), "name": h.name, "page": h.page} for h in hits}.values()
    )
    chunks = [(h.name, h.text) for h in hits]
    return StreamingResponse(
        answer(room_id, body.content, chunks, history[::-1], citations, llm), media_type="text/event-stream"
    )


def sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def answer(room_id, question, chunks, history, citations, llm) -> AsyncIterator[str]:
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
