"""Demo rows for the Queue page, in the database from .env. Every name starts with "demo-".

    cd apps/api && uv run python tools/seed_queue.py           # add them (replacing earlier demo rows)
    cd apps/api && uv run python tools/seed_queue.py --clear   # remove them

Each row gets an attempt history: one running (mid-guard), one retrying (model server down at embed), one failed
after 3 attempts, one unreadable, one done. No file is stored for them. The running row is claimed now, so it shows
as running until the 10-minute stale window passes; the retrying row waits for the next sweep (every 30 s while the
API runs). Either retry then finds the file missing and ends as failed ("could not be read").
"""

import asyncio
import sys
import uuid
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, func

from app.features.jobs.models import IndexAttempt
from app.features.sources.models import Source
from app.platform.db import Session, engine

DOWN = "The model server did not respond."
UNREADABLE = "This file could not be read; it may be damaged."
UP_TO_EMBED = {"extract": 2_840, "chunk": 41, "guard": 6_120, "embed": 30_000}
ALL = {"extract": 1_930, "chunk": 28, "guard": 4_410, "embed": 2_260, "save": 95}

GAVE_UP = "The model server did not respond after several tries."
RUNNING = {"extract": 2_150, "chunk": 33}

# name, kind, status, error, claimed now, minutes since upload,
#   attempts: (stage, outcome, error, timings, minutes since it started, seconds it ran or None while running)
DEMO = [
    ("demo-scanned-contract.pdf", "pdf", "failed", UNREADABLE, False, 45,
        [("extract", "failed", UNREADABLE, {"extract": 3_400}, 44, 3)]),
    ("demo-price-list.xlsx", "xlsx", "failed", GAVE_UP, False, 30,
        [("embed", "retrying", DOWN, UP_TO_EMBED, 29, 39),
         ("embed", "retrying", DOWN, UP_TO_EMBED, 22, 39),
         ("embed", "failed", GAVE_UP, UP_TO_EMBED, 12, 39)]),
    ("demo-returns-policy.docx", "docx", "indexing", None, False, 6,
        [("embed", "retrying", DOWN, UP_TO_EMBED, 5, 39)]),
    ("demo-shipping-faq.pdf", "pdf", "indexing", None, True, 1,
        [("guard", "running", None, RUNNING, 0.5, None)]),
    ("demo-welcome-guide.docx", "docx", "indexed", None, False, 90,
        [("done", "succeeded", None, ALL, 89, 9)]),
]  # fmt: skip


async def main(clear: bool) -> None:
    async with Session() as session:
        await session.execute(delete(Source).where(Source.name.startswith("demo-")))  # attempts go with them
        if not clear:
            for name, kind, status, error, claimed, ago, attempts in DEMO:
                source_id = uuid.uuid4()
                started = [func.now() - timedelta(minutes=a[4]) for a in attempts]
                session.add(
                    Source(
                        id=source_id,
                        name=name,
                        kind=kind,
                        size=48_000,
                        sha256=name,  # unique, and never the hash of a real upload
                        stored_as=name,  # no such file: a retry fails as unreadable
                        status=status,
                        attempts=len(attempts),
                        error=error,
                        claimed_at=started[-1] if claimed else None,
                        created_at=func.now() - timedelta(minutes=ago),
                    )
                )
                await session.flush()
                session.add_all(
                    IndexAttempt(
                        source_id=source_id,
                        number=number,
                        stage=stage,
                        outcome=outcome,
                        error=reason,
                        timings=timings,
                        started_at=begun,
                        finished_at=None if took is None else begun + timedelta(seconds=took),
                    )
                    for number, ((stage, outcome, reason, timings, _, took), begun) in enumerate(
                        zip(attempts, started, strict=True), 1
                    )
                )
        await session.commit()
    await engine.dispose()
    print("Demo rows removed." if clear else f"Added {len(DEMO)} demo rows.")


asyncio.run(main("--clear" in sys.argv))
