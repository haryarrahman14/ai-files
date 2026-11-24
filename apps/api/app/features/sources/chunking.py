"""Pages become chunks within max_chars that never span two pages. Blocks (separated by blank lines) stay whole when
they fit: a "# " heading is carried into every chunk of its section, a table (lines with " | ") is split between rows
with its header repeated, and a long paragraph is split between words with overlap."""

import re


def chunk(
    pages: list[tuple[int | None, str]], max_chars: int = 1000, overlap: int = 200
) -> list[tuple[int | None, str]]:
    return [(page, piece) for page, text in pages for piece in _page(text, max_chars, overlap)]


def _page(text: str, max_chars: int, overlap: int) -> list[str]:
    out, heading, blocks = [], "", []

    def flush() -> None:
        if blocks:
            out.append(heading + "\n\n".join(blocks))
            blocks.clear()

    for block in filter(None, (b.strip() for b in re.split(r"\n\s*\n", text))):
        if block.startswith("# ") and "\n" not in block and len(block) <= max_chars // 4:
            flush()
            heading = block + "\n\n"
            continue
        if len(heading + "\n\n".join([*blocks, block])) <= max_chars:
            blocks.append(block)
            continue
        flush()
        room = max_chars - len(heading)
        if len(block) <= room:
            blocks.append(block)
            continue
        lines = block.split("\n")
        table = len(lines) > 1 and all(" | " in line for line in lines)
        # ponytail: a table row too long to fit with its header is split between words like a paragraph and loses
        # the header; split it between cells if wide tables show up
        for piece in _rows(lines, room) if table else [block]:
            out += [heading + p for p in ([piece] if len(piece) <= room else _words(piece, room, overlap))]
    flush()
    return out


def _rows(lines: list[str], room: int) -> list[str]:
    """Whole rows, each piece starting with the header row."""
    header, pieces = lines[0], [[]]
    for row in lines[1:]:
        if pieces[-1] and len("\n".join([header, *pieces[-1], row])) > room:
            pieces.append([])
        pieces[-1].append(row)
    return ["\n".join([header, *piece]) for piece in pieces]


def _words(text: str, max_chars: int, overlap: int) -> list[str]:
    """Overlapping pieces of whole words; a "word" longer than max_chars is the only thing ever cut."""
    words = [m.span() for m in re.finditer(rf"\S{{1,{max_chars}}}", text)]
    out, i = [], 0
    while i < len(words):
        j = i
        while j + 1 < len(words) and words[j + 1][1] - words[i][0] <= max_chars:
            j += 1
        out.append(text[words[i][0] : words[j][1]])
        if j + 1 == len(words):
            break
        end = words[j][1]
        i = next(n for n in range(i + 1, j + 2) if words[n][0] >= end - overlap)
    return out
