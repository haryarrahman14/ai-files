"""Rooms and messages. An answer streams as server-sent events: token... then one done event. Readers rate answers."""

import uuid

from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse

from app.features.chat import service
from app.features.chat.schemas import Ask, Feedback, MessageOut, RoomOut, RoomPatch
from app.platform.db import Db
from app.platform.llm import LLMDep
from app.platform.ratelimit import rate_limit

router = APIRouter(prefix="/rooms", tags=["chat"])
messages_router = APIRouter(prefix="/messages", tags=["chat"])


@router.post("", status_code=201, response_model=RoomOut)
async def create_room(session: Db):
    return await service.create_room(session)


@router.get("", response_model=list[RoomOut])
async def list_rooms(session: Db):
    return await service.list_rooms(session)


@router.patch("/{room_id}", response_model=RoomOut)
async def update_room(room_id: uuid.UUID, body: RoomPatch, session: Db):
    """Rename (`title`) and/or set the collection filter (`collection`, null for every source)."""
    return await service.update_room(session, room_id, body)


@router.delete("/{room_id}", status_code=204, response_class=Response)
async def delete_room(room_id: uuid.UUID, session: Db) -> None:
    await service.delete_room(session, room_id)


@router.get("/{room_id}/messages", response_model=list[MessageOut])
async def list_messages(room_id: uuid.UUID, session: Db):
    return await service.list_messages(session, room_id)


@router.post("/{room_id}/messages", dependencies=[Depends(rate_limit)])
async def ask(room_id: uuid.UUID, body: Ask, session: Db, llm: LLMDep):
    stream = await service.ask(session, llm, room_id, body.content)
    return StreamingResponse(stream, media_type="text/event-stream")


@messages_router.post("/{message_id}/feedback", status_code=204, response_class=Response)
async def rate_answer(message_id: uuid.UUID, body: Feedback, session: Db) -> None:
    """A reader's thumbs up or down on an answer; sending again replaces it."""
    await service.rate_answer(session, message_id, body.value)
