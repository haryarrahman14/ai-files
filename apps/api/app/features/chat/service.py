"""Rooms and messages, and answering a question: the ask graph (app.features.chat.graph) streamed as server-sent
events, and a reader's feedback on an answer."""

import json
import uuid
from collections.abc import AsyncIterator

from fastapi import HTTPException
from sqlalchemy import Row, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.features.chat.graph import AskContext, ask_graph
from app.features.chat.models import Message, Room
from app.features.chat.prompt import HISTORY
from app.features.chat.retrieval import ChunkRetriever
from app.features.chat.schemas import TITLE_CHARS, RoomPatch
from app.platform.db import Session
from app.platform.tracing import new_trace, score_feedback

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
    return {"id": room.id, "title": None, "preview": None, "collection": None, "updated_at": room.updated_at}


async def list_rooms(session: AsyncSession) -> list[Row]:
    preview = _last_message_preview().where(Message.room_id == Room.id).scalar_subquery()
    columns = (Room.id, Room.title, preview.label("preview"), Room.collection, Room.updated_at)
    query = select(*columns).order_by(Room.updated_at.desc())
    return list((await session.execute(query)).all())


async def delete_room(session: AsyncSession, room_id: uuid.UUID) -> None:
    if await session.scalar(delete(Room).where(Room.id == room_id).returning(Room.id)) is None:
        raise HTTPException(404, "Room not found.")
    await session.commit()  # its messages go with it (ON DELETE CASCADE)


async def list_messages(session: AsyncSession, room_id: uuid.UUID) -> list[Message]:
    await get_room(session, room_id)
    query = select(Message).where(Message.room_id == room_id).order_by(Message.created_at)
    return list((await session.scalars(query)).all())


async def update_room(session: AsyncSession, room_id: uuid.UUID, patch: RoomPatch) -> dict:
    """Rename and/or set the room's collection filter; only the fields sent change."""
    room = await get_room(session, room_id)
    if patch.title is not None:
        room.title = patch.title  # a set title is kept when the first question arrives
    if "collection" in patch.model_fields_set:
        room.collection = patch.collection
    await session.commit()
    preview = await session.scalar(_last_message_preview().where(Message.room_id == room_id))
    return {
        "id": room.id,
        "title": room.title,
        "preview": preview,
        "collection": room.collection,
        "updated_at": room.updated_at,
    }


async def ask(session: AsyncSession, llm, room_id: uuid.UUID, question: str) -> AsyncIterator[str]:
    """Run the ask graph up to and including retrieval, store the question, and return the answer stream.

    The graph streams as it runs, but an HTTP status can only be chosen before the first byte. So the first part
    runs here: a missing room (404) or a model server that cannot rewrite or embed (503) fails before streaming,
    with nothing saved. The rest of the same run (the answer's tokens) is read by `relay` inside the response."""
    room = await get_room(session, room_id)
    earlier = select(Message.role, Message.content).where(Message.room_id == room_id)
    newest = await session.execute(earlier.order_by(Message.created_at.desc()).limit(HISTORY))
    history = [tuple(r) for r in newest][::-1]

    trace_id, callbacks = new_trace()
    run = ask_graph.astream(
        {"question": question, "history": history},
        config={"callbacks": callbacks, "run_name": "ask", "metadata": {"langfuse_session_id": str(room_id)}},
        context=AskContext(llm=llm, retriever=ChunkRetriever(session=session, llm=llm, collection=room.collection)),
        stream_mode=["updates", "custom"],
        version="v2",
    )
    try:
        documents = await _until_retrieved(run)
    except Exception:  # the model server is down, or the embedding model is missing
        await run.aclose()
        raise HTTPException(503, "The model server is not available.") from None

    session.add(Message(room_id=room_id, role="user", content=question))
    room.title = room.title or short_title(question)
    room.updated_at = func.now()
    await session.commit()

    # citations come from what retrieval found, never from what the model writes
    citations = list(
        {
            (d.metadata["source_id"], d.metadata["page"]): {
                "source_id": d.metadata["source_id"],
                "name": d.metadata["name"],
                "page": d.metadata["page"],
            }
            for d in documents
        }.values()
    )
    return relay(run, room_id, citations, grounded=bool(documents), trace_id=trace_id)


async def _until_retrieved(run: AsyncIterator[dict]) -> list:
    """Read the graph's stream until the retrieve step has finished, and return what it found."""
    async for part in run:
        if part["type"] == "updates" and "retrieve" in part["data"]:
            return part["data"]["retrieve"]["documents"]
    raise RuntimeError("the ask graph ended before retrieval")


def sse(event: str, data: object) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


async def relay(run, room_id, citations, grounded: bool, trace_id: str | None) -> AsyncIterator[str]:
    """token events as the graph writes them, then one done event; the answer is stored before done is sent."""
    answer = ""
    try:
        async for part in run:
            if part["type"] == "custom":
                yield sse("token", part["data"])
            elif part["type"] == "updates":
                for step in part["data"].values():
                    answer = (step or {}).get("answer", answer)
    finally:
        await run.aclose()  # a reader who leaves mid-answer stops the model too

    async with Session() as session:  # the request's session is closed by the time the stream runs
        message = Message(room_id=room_id, role="assistant", content=answer, citations=citations, trace_id=trace_id)
        session.add(message)
        await session.execute(update(Room).where(Room.id == room_id).values(updated_at=func.now()))
        await session.commit()
    yield sse("done", {"id": str(message.id), "grounded": grounded, "citations": citations})


async def rate_answer(session: AsyncSession, message_id: uuid.UUID, value: str) -> None:
    """Store a reader's thumbs up or down on an answer, and send it to the answer's trace when tracing is on."""
    message = await session.get(Message, message_id)
    if message is None:
        raise HTTPException(404, "Message not found.")
    if message.role != "assistant":
        raise HTTPException(422, "Only answers can be rated.")
    message.feedback = value
    await session.commit()
    score_feedback(message.trace_id, score_id=f"feedback-{message.id}", up=value == "up")
