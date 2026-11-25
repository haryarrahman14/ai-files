"""Demo rows for the Queue page, in the database from .env. Every name starts with "demo-".

    cd apps/api && uv run python tools/seed_queue.py           # add them (replacing earlier demo rows)
    cd apps/api && uv run python tools/seed_queue.py --clear   # remove them

No file is stored for them. The two "indexing" rows are claimed now, so they show as running until the 10-minute
stale window passes; then the sweep retries them, the file is missing, and they end as failed ("could not be read").
"""

import asyncio
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, func

from app.features.sources.models import Source
from app.platform.db import Session, engine

# name, kind, status, attempts, error, minutes ago
DEMO = [
    ("demo-scanned-contract.pdf", "pdf", "failed", 1, "This file could not be read; it may be damaged.", 45),
    ("demo-price-list.xlsx", "xlsx", "failed", 3, "The model server did not respond after several tries.", 30),
    ("demo-returns-policy.docx", "docx", "indexing", 2, None, 4),
    ("demo-shipping-faq.pdf", "pdf", "indexing", 1, None, 1),
]


async def main(clear: bool) -> None:
    async with Session() as session:
        await session.execute(delete(Source).where(Source.name.startswith("demo-")))
        if not clear:
            session.add_all(
                Source(
                    name=name,
                    kind=kind,
                    size=48_000,
                    sha256=name,  # unique, and never the hash of a real upload
                    stored_as=name,  # no such file: a retry fails as unreadable
                    status=status,
                    attempts=attempts,
                    error=error,
                    claimed_at=func.now() if status == "indexing" else None,
                    created_at=func.now() - timedelta(minutes=ago),
                )
                for name, kind, status, attempts, error, ago in DEMO
            )
        await session.commit()
    await engine.dispose()
    print("Demo rows removed." if clear else f"Added {len(DEMO)} demo rows.")


asyncio.run(main("--clear" in sys.argv))
