"""Indexing attempt history: one row per try of a source, written by the worker and read by the job monitor."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.db import Base


class IndexAttempt(Base):
    """One indexing try of a source, for the job monitor: the stage it reached, how long each stage took, the end."""

    __tablename__ = "index_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sources.id", ondelete="CASCADE"), index=True
    )
    number: Mapped[int] = mapped_column(Integer)  # 1 for the first try since the upload or the last reindex
    stage: Mapped[str] = mapped_column(Text)  # extract | chunk | guard | embed | save | done
    outcome: Mapped[str] = mapped_column(Text, server_default="running")  # running | succeeded | retrying | failed
    error: Mapped[str | None] = mapped_column(Text)
    timings: Mapped[dict[str, int]] = mapped_column(JSONB, server_default="{}")  # stage -> ms, stages it reached
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
