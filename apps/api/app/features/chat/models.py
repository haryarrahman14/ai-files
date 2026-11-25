import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.db import Base


class Room(Base):
    __tablename__ = "rooms"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title: Mapped[str | None] = mapped_column(Text)  # the first question, shortened
    collection: Mapped[str | None] = mapped_column(Text)  # when set, questions search only sources with this label
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (Index("messages_room_id_created_at_idx", "room_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    room_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("rooms.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(Text)  # user | assistant
    content: Mapped[str] = mapped_column(Text)
    # a snapshot of what retrieval found, so a later delete or rename does not rewrite history
    citations: Mapped[list[dict]] = mapped_column(JSONB, server_default="[]")
    feedback: Mapped[str | None] = mapped_column(Text)  # up | down, on answers only
    trace_id: Mapped[str | None] = mapped_column(Text)  # the answer's Langfuse trace; None when tracing is off
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
