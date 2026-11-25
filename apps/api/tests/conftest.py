import os
import shutil
import tempfile
from pathlib import Path

UPLOADS = Path(tempfile.mkdtemp(prefix="aifiles-test-"))
os.environ.update(
    DATABASE_URL="postgresql+asyncpg://postgres:postgres@127.0.0.1:5434/aifiles_test",
    UPLOAD_DIR=str(UPLOADS),
    CHAT_RATE_PER_MIN="1000",
    LANGFUSE_PUBLIC_KEY="",  # tracing off, whatever .env says
    LANGFUSE_SECRET_KEY="",
)
# the fake bag-of-words embedding scores far lower than a real model; set RELEVANCE_MIN to override for live runs
os.environ.setdefault("RELEVANCE_MIN", "0.15")

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.main import app  # noqa: E402
from app.platform.db import Base, engine  # noqa: E402
from app.platform.llm import get_llm  # noqa: E402

from support import FakeLLM  # noqa: E402


@pytest.fixture(scope="session")
async def schema():
    """Fresh tables once per run. Only tests that touch HTTP need Postgres (`make db`)."""
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()
    shutil.rmtree(UPLOADS, ignore_errors=True)


@pytest.fixture
def llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
async def client(schema, llm):
    async with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())
    for path in UPLOADS.iterdir():
        path.unlink()
    app.dependency_overrides[get_llm] = lambda: llm
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def uploads() -> Path:
    return UPLOADS
