"""Rooms and messages. An answer streams as server-sent events: token... then one done event."""

import uuid

from fastapi import APIRouter, Depends, Response
from fastapi.responses import StreamingResponse

from app.features.chat import service
from app.features.chat.schemas import Ask, MessageOut, Rename, RoomOut
from app.platform.db import Db
from app.platform.llm import LLMDep
from app.platform.ratelimit import rate_limit

router = APIRouter(prefix="/rooms", tags=["chat"])


@router.post("", status_code=201, response_model=RoomOut)
async def create_room(session: Db):
    return await service.create_room(session)


@router.get("", response_model=list[RoomOut])
async def list_rooms(session: Db):
    return await service.list_rooms(session)


@router.patch("/{room_id}", response_model=RoomOut)
async def rename_room(room_id: uuid.UUID, body: Rename, session: Db):
    return await service.rename_room(session, room_id, body.title)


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
