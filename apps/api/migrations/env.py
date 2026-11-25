"""Alembic runs against settings.database_url with the app's async engine. Online mode only."""

import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import create_async_engine

import app.features.chat.models
import app.features.jobs.models
import app.features.sources.models  # noqa: F401  (registers the tables on Base.metadata for autogenerate)
from app.platform.config import settings
from app.platform.db import Base

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)


def run(connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def main() -> None:
    engine = create_async_engine(settings.database_url, poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(run)
    await engine.dispose()


asyncio.run(main())
