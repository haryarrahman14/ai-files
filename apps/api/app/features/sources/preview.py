"""A readable HTML page of a stored Word or Excel file. Every bit of document text is escaped; formulas never run.

Run as `python -m app.features.sources.preview <path> <kind>` it prints the page; the service runs it in its own
process with a timeout, exactly like extraction.
"""

import contextlib
import sys
from html import escape
from itertools import islice
from pathlib import Path

MAX_ROWS = 500  # per sheet

STYLE = """
:root{color-scheme:light dark;--fg:#17181d;--muted:#63656d;--line:#d4d4d8;--head:#dcdcdf;--bg:#e9e9eb}
@media (prefers-color-scheme:dark){:root{--fg:#e9ebf3;--muted:#8d91a1;--line:#33364a;--head:#272a39;--bg:#1b1d29}}
body{margin:0;padding:20px 24px;background:var(--bg);color:var(--fg);
font:15px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}
body>:first-child{margin-top:0}
h1,h2,h3{line-height:1.3;margin:1.4em 0 .5em}h1{font-size:1.4em}h2{font-size:1.2em}h3{font-size:1.05em}
p{margin:0 0 .8em;max-width:72ch;white-space:pre-wrap}
table{border-collapse:collapse;margin:0 0 1.2em;font-size:14px;display:block;overflow-x:auto}
td{border:1px solid var(--line);padding:6px 10px;vertical-align:top;white-space:pre-wrap}
tr:first-child td{background:var(--head);font-weight:600}
.note{color:var(--muted);font-size:13px}
"""


def page(body: str) -> str:
    return f'<!doctype html><html lang="en"><meta charset="utf-8"><style>{STYLE}</style><body>{body}</body></html>'


def table(rows) -> str:
    cells = ("".join(f"<td>{escape(text)}</td>" for text in row) for row in rows)
    return "<table>" + "".join(f"<tr>{tr}</tr>" for tr in cells) + "</table>"


def _docx(path: Path) -> str:
    from docx import Document
    from docx.table import Table

    parts = []
    for block in Document(str(path)).iter_inner_content():
        if isinstance(block, Table):
            parts.append(table([cell.text for cell in row.cells] for row in block.rows))
        elif block.text.strip():
            style = block.style.name if block.style is not None else ""
            level = {"Title": 1, "Heading 1": 2}.get(style, 3 if style.startswith("Heading") else 0)
            parts.append(f"<h{level}>{escape(block.text)}</h{level}>" if level else f"<p>{escape(block.text)}</p>")
    return "".join(parts)


def _xlsx(path: Path) -> str:
    from openpyxl import load_workbook

    with path.open("rb") as f:  # read_only streams rows; data_only reads saved values, never a formula
        book = load_workbook(f, read_only=True, data_only=True)
        parts = []
        for sheet in book.worksheets:
            rows = sheet.iter_rows(values_only=True)
            cells = (["" if v is None else str(v) for v in row] for row in islice(rows, MAX_ROWS))
            kept = (row for row in cells if any(row))
            parts.append(f"<h2>{escape(sheet.title)}</h2>" + table(kept))
            if next(rows, None) is not None:
                parts.append(f'<p class="note">Only the first {MAX_ROWS} rows are shown.</p>')
        book.close()
    return "".join(parts)


def render(path: Path, kind: str) -> str:
    body = {"docx": _docx, "xlsx": _xlsx}[kind](path)
    return page(body or '<p class="note">This file has no text to show.</p>')


if __name__ == "__main__":
    with contextlib.redirect_stdout(sys.stderr):  # keep library chatter out of the page
        html = render(Path(sys.argv[1]), sys.argv[2])
    sys.stdout.buffer.write(html.encode())
