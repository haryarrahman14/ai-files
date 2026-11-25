"""Retrieval metrics and a plain-text table, shared by the experiments. Imports nothing from the app, so the
PGVectorStore experiment (which runs in its own environment) can use it too."""

import statistics
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass


@dataclass
class Retrieval:
    found: int  # questions whose expected chunk is in the top 5
    first: int  # ... at rank 1
    mrr: float  # mean reciprocal rank (0 when not found)
    asked: int
    kept_out: int | None  # off-topic questions that retrieved nothing (None when not measured)
    off_topic: int
    median_ms: float
    missed: list[str]  # the questions not found in the top 5

    def row(self) -> list[str]:
        kept = "n/a" if self.kept_out is None else f"{self.kept_out}/{self.off_topic}"
        return [
            f"{self.found}/{self.asked}",
            f"{self.first}/{self.asked}",
            f"{self.mrr:.3f}",
            kept,
            f"{self.median_ms:.0f} ms",
        ]


RETRIEVAL_HEADER = ["found in top 5", "at rank 1", "MRR", "off-topic kept out", "median search"]


async def measure(
    search: Callable[[str], Awaitable[list[str]]],
    questions: list[tuple[str, list[str]]],
    off_topic: list[str] | None = None,
) -> Retrieval:
    """`search` returns the retrieved chunk texts, best first. A question counts as found at the first chunk that
    holds every expected string. Off-topic questions pass when nothing comes back."""
    ranks, times = [], []
    for question, expect in questions:
        start = time.perf_counter()
        texts = await search(question)
        times.append((time.perf_counter() - start) * 1000)
        ranks.append(next((i for i, t in enumerate(texts, 1) if all(e in t for e in expect)), 0))
    kept_out = None
    if off_topic is not None:
        kept_out = 0
        for question in off_topic:
            kept_out += not await search(question)
    return Retrieval(
        found=sum(1 for r in ranks if r),
        first=ranks.count(1),
        mrr=sum(1 / r for r in ranks if r) / len(ranks),
        asked=len(ranks),
        kept_out=kept_out,
        off_topic=len(off_topic or []),
        median_ms=statistics.median(times),
        missed=[q for (q, _), r in zip(questions, ranks, strict=True) if not r],
    )


def table(header: list[str], rows: list[list[str]]) -> str:
    """A plain-text table, columns padded to fit."""
    widths = [max(len(str(c)) for c in col) for col in zip(header, *rows, strict=True)]

    def line(cells: list[str]) -> str:
        return "  ".join(str(c).ljust(w) for c, w in zip(cells, widths, strict=True)).rstrip()

    return "\n".join([line(header), line(["-" * w for w in widths]), *map(line, rows)])
