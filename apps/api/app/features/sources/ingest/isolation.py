"""Parsers run in a child process: a hostile file can hang or crash only that process, which is killed at the
timeout. Extraction (for indexing) and the Word/Excel preview both go through here."""

import asyncio
import json
import sys
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[4]  # where `python -m app...` resolves
EXTRACT_TIMEOUT = 120  # seconds; one OCR run, model load included, takes ~1 s
PARSERS = asyncio.Semaphore(2)  # each parser is its own process (OCR loads its models); never more than two


class ExtractFailed(Exception):
    """The parser process exited with an error; its stderr tail is the message (logged, never shown)."""


async def extract_isolated(path: Path, kind: str) -> list[tuple[int | None, str]]:
    """The file's pages as (page number or None, text), parsed by ingest/extract.py in its own process."""
    # ponytail: no memory cap on the parser process; add setrlimit if hostile uploads become a real risk
    async with PARSERS:
        return [(page, text) for page, text in json.loads(await _run_parser("extract", path, kind))]


async def preview_isolated(path: Path, kind: str) -> str:
    """The HTML preview of a Word or Excel file, built by ingest/preview.py in its own process."""
    async with PARSERS:
        return (await _run_parser("preview", path, kind)).decode()


async def _run_parser(module: str, path: Path, kind: str) -> bytes:
    proc = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        f"app.features.sources.ingest.{module}",
        str(path),
        kind,
        cwd=API_ROOT,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    try:
        async with asyncio.timeout(EXTRACT_TIMEOUT):
            out, err = await proc.communicate()
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise
    if proc.returncode:
        raise ExtractFailed(err.decode(errors="replace")[-1000:])
    return out
