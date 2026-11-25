"""Uploaded files and their chunks. A source is also the indexing job: see app.features.jobs."""

import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import Computed, DateTime, ForeignKey, Index, Integer, Text, func
from sqlalchemy.dialects.postgresql import TSVECTOR, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.features.jobs.models import IndexAttempt
from app.platform.db import Base

EMBED_DIM = 1024  # bge-m3
# 'simple' keeps exact codes and names, 'indonesian' adds stemmed forms (dibayar, pembayaran -> bayar)
TSV = "to_tsvector('simple', text) || to_tsvector('indonesian', text)"


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(Text)  # shown to people only, never used as a path
    collection: Mapped[str | None] = mapped_column(Text)  # optional label; a room can search only one
    kind: Mapped[str] = mapped_column(Text)
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(Text, unique=True)
    stored_as: Mapped[str] = mapped_column(Text)  # random file name inside settings.upload_dir
    status: Mapped[str] = mapped_column(Text, server_default="indexing")  # indexing | indexed | failed
    chunks: Mapped[int] = mapped_column(Integer, server_default="0")
    quarantined: Mapped[int] = mapped_column(Integer, server_default="0")  # chunks the upload guard kept out
    error: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(Integer, server_default="0")  # indexing tries so far
    claimed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))  # when a worker took it
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # newest first; deleted with the source by the database (ON DELETE CASCADE)
    history: Mapped[list[IndexAttempt]] = relationship(order_by="IndexAttempt.number.desc()", viewonly=True)


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (
        Index(
            "chunks_embedding_idx",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("chunks_tsv_idx", "tsv", postgresql_using="gin"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sources.id", ondelete="CASCADE"), index=True
    )
    page: Mapped[int | None] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBED_DIM))
    embed_model: Mapped[str] = mapped_column(Text)  # vectors from two models are never compared
    tsv: Mapped[str] = mapped_column(TSVECTOR, Computed(TSV, persisted=True))


class QuarantinedChunk(Base):
    """A chunk the upload guard held back: kept for review only, in its own table so search can never reach it."""

    __tablename__ = "quarantined_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sources.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int] = mapped_column(Integer)  # the chunker's index, to merge with stored chunks in order
    page: Mapped[int | None] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
