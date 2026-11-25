"""A preview page that looks like the file: a spreadsheet grid for Excel, a white page for Word.

Every bit of document text is escaped and formulas never run; the page has no script, so switching sheets is
plain links plus CSS `:target`. Run as `python -m app.features.sources.ingest.preview <path> <kind>` it prints the
page; isolation.py runs it in its own process with a timeout, exactly like extraction.
"""

import contextlib
import datetime as dt
import sys
from html import escape
from itertools import islice
from pathlib import Path

MAX_ROWS = 500  # per sheet
MAX_COLS = 52  # A..AZ
MIN_ROWS, MIN_COLS = 40, 12  # a short sheet still fills the view with an empty grid, like a spreadsheet app

BASE = ":root{color-scheme:light dark}*{box-sizing:border-box}html,body{margin:0}"

SHEET_STYLE = """
:root{--bg:#fff;--fg:#1f2328;--grid:#e1e3e6;--head:#f3f4f6;--head-fg:#5f6670;--edge:#c9ccd1;--tab:#e9eaed;--on:#1a7f45}
@media (prefers-color-scheme:dark){:root{--bg:#1e1f24;--fg:#e4e6eb;--grid:#34363d;--head:#26282e;--head-fg:#9aa0aa;
--edge:#44474f;--tab:#2b2d33;--on:#5fd08f}}
html,body{height:100%}
body{display:flex;flex-direction:column;background:var(--bg);color:var(--fg);
font:13px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{flex:1;position:relative;min-height:0}
.sheet{position:absolute;inset:0;overflow:auto;display:none}
.sheet:target,main:not(:has(.sheet:target)) .sheet:first-child{display:block}
table{border-collapse:separate;border-spacing:0;table-layout:fixed}
th,td{height:22px;padding:0 6px;border-right:1px solid var(--grid);border-bottom:1px solid var(--grid);
white-space:nowrap;overflow:hidden;text-overflow:ellipsis;text-align:left}
th{position:sticky;background:var(--head);color:var(--head-fg);font-weight:500;text-align:center;
border-color:var(--edge)}
thead th{top:0;z-index:1}
tbody th{left:0;font-size:12px}
thead th:first-child{left:0;z-index:2}
td.num{text-align:right;font-variant-numeric:tabular-nums}
.note{position:sticky;left:0;margin:0;padding:8px 10px;color:var(--head-fg);font-size:12px}
nav{display:flex;gap:2px;overflow-x:auto;padding:0 8px;background:var(--head);border-top:1px solid var(--edge);
flex:none}
nav a{padding:6px 14px;color:var(--head-fg);text-decoration:none;white-space:nowrap;border-bottom:2px solid
transparent}
nav a:hover{background:var(--tab)}
"""

DOC_STYLE = """
:root{--desk:#e6e7ea}
@media (prefers-color-scheme:dark){:root{--desk:#2a2c31}}
body{background:var(--desk);padding:24px 16px;min-height:100vh}
.page{width:min(210mm,100%);aspect-ratio:210/297;margin:0 auto;padding:min(25.4mm,7vw);background:#fff;color:#1b1b1b;
color-scheme:light;box-shadow:0 1px 3px rgba(0,0,0,.18),0 6px 20px rgba(0,0,0,.12);
font:11pt/1.15 Calibri,Carlito,"Segoe UI",Arial,sans-serif;overflow-wrap:anywhere}
.page>:first-child{margin-top:0}
p,li{margin:0 0 8pt;white-space:pre-wrap}
li{margin-bottom:2pt}
ul,ol{margin:0 0 8pt;padding-left:.35in}
h1,h2,h3{font-family:"Calibri Light",Carlito,"Segoe UI",Arial,sans-serif;font-weight:400;line-height:1.1}
h1{font-size:28pt;margin:0 0 8pt;letter-spacing:-.5px}
h2{font-size:16pt;color:#2f5496;margin:16pt 0 6pt}
h3{font-size:13pt;color:#2f5496;margin:12pt 0 4pt}
table{border-collapse:collapse;margin:0 0 8pt;width:100%}
td{border:1px solid #8c8c8c;padding:2pt 5.4pt;vertical-align:top;white-space:pre-wrap}
.note{color:#6b6b6b}
"""


def page(style: str, body: str) -> str:
    return (
        f'<!doctype html><html lang="en"><meta charset="utf-8"><style>{BASE}{style}</style><body>{body}</body></html>'
    )


# Excel


def column(n: int) -> str:  # 1 -> A, 27 -> AA
    name = ""
    while n:
        n, r = divmod(n - 1, 26)
        name = chr(65 + r) + name
    return name


def cell(value) -> tuple[str, bool]:
    """The value as shown in a sheet, and whether it lines up like a number."""
    if value is None:
        return "", False
    if isinstance(value, bool):
        return str(value).upper(), False
    if isinstance(value, int | float):
        return (f"{value:.15g}" if isinstance(value, float) else str(value)), True
    if isinstance(value, dt.datetime):
        return value.strftime("%Y-%m-%d" if value.time() == dt.time() else "%Y-%m-%d %H:%M"), True
    if isinstance(value, dt.date | dt.time):
        return value.isoformat(), True
    return str(value), False


def grid(rows: list[list]) -> str:
    width = max(map(len, rows), default=0)
    while width and all(len(r) < width or r[width - 1] is None for r in rows):
        width -= 1  # sheets often claim empty, merely formatted columns
    while rows and not any(v is not None for v in rows[-1][:width]):
        rows.pop()
    note = f'<p class="note">Only the first {MAX_COLS} columns are shown.</p>' if width > MAX_COLS else ""
    width = max(min(width, MAX_COLS), MIN_COLS)
    rows += [[]] * (MIN_ROWS - len(rows))
    shown = [[cell(v) for v in (r + [None] * width)[:width]] for r in rows]
    widths = [min(max([8] + [len(text) for text, _ in col]) * 7 + 14, 260) for col in zip(*shown, strict=True)]
    cols = '<col style="width:46px">' + "".join(f'<col style="width:{w}px">' for w in widths)
    head = "<th></th>" + "".join(f"<th>{column(c)}</th>" for c in range(1, width + 1))
    body = "".join(
        f"<tr><th>{n}</th>"
        + "".join(
            f'<td class="num">{escape(t)}</td>' if num else f'<td title="{escape(t)}">{escape(t)}</td>' for t, num in r
        )
        + "</tr>"
        for n, r in enumerate(shown, 1)
    )
    table = f'<table style="width:{46 + sum(widths)}px"><colgroup>{cols}</colgroup>'
    return f"{table}<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>{note}"


def _xlsx(path: Path) -> str:
    from openpyxl import load_workbook

    with path.open("rb") as f:  # read_only streams rows; data_only reads saved values, never a formula
        book = load_workbook(f, read_only=True, data_only=True)
        sheets, tabs, active = [], [], []
        for i, sheet in enumerate(book.worksheets, 1):
            rows = sheet.iter_rows(values_only=True)
            html = grid([list(r) for r in islice(rows, MAX_ROWS)])
            if next(rows, None) is not None:
                html += f'<p class="note">Only the first {MAX_ROWS} rows are shown.</p>'
            sheets.append(f'<section class="sheet" id="sheet-{i}">{html}</section>')
            tabs.append(f'<a href="#sheet-{i}">{escape(sheet.title)}</a>')
            active.append(f"main:has(#sheet-{i}:target)~nav a[href='#sheet-{i}']")
        book.close()
    on = "main:not(:has(.sheet:target))~nav a:first-child," + ",".join(active)
    style = f"{on}{{background:var(--bg);color:var(--on);font-weight:600;border-bottom-color:var(--on)}}"
    return page(SHEET_STYLE + style, f"<main>{''.join(sheets)}</main><nav>{''.join(tabs)}</nav>")


# Word

ALIGN = {1: "center", 2: "right", 3: "justify"}  # WD_ALIGN_PARAGRAPH


def runs(paragraph) -> str:
    from docx.text.hyperlink import Hyperlink

    out = []
    for item in paragraph.iter_inner_content():
        for run in item.runs if isinstance(item, Hyperlink) else [item]:
            text = escape(run.text)
            for on, tag in [(run.underline, "u"), (run.italic, "em"), (run.bold, "strong")]:
                if on and text:
                    text = f"<{tag}>{text}</{tag}>"
            out.append(text)
    return "".join(out)


def cell_text(table_cell) -> str:
    return "\n".join(runs(p) for p in table_cell.paragraphs)


def _docx(path: Path) -> str:
    from docx import Document
    from docx.table import Table

    parts, open_list = [], ""
    for block in Document(str(path)).iter_inner_content():
        if isinstance(block, Table):
            cells = ("".join(f"<td>{cell_text(c)}</td>" for c in row.cells) for row in block.rows)
            tag, html = "", "<table>" + "".join(f"<tr>{tr}</tr>" for tr in cells) + "</table>"
        elif block.text.strip():
            style = block.style.name if block.style is not None else ""
            level = {"Title": 1, "Heading 1": 2}.get(style, 3 if style.startswith("Heading") else 0)
            numbered = block._p.pPr is not None and block._p.pPr.numPr is not None
            tag = (
                "ol" if style.startswith("List Number") else "ul" if style.startswith("List Bullet") or numbered else ""
            )
            align = ALIGN.get(block.paragraph_format.alignment)
            attr = f' style="text-align:{align}"' if align else ""
            name = f"h{level}" if level else "li" if tag else "p"
            html = f"<{name}{attr}>{runs(block)}</{name}>"
        else:
            continue
        if tag != open_list:
            parts.append((f"</{open_list}>" if open_list else "") + (f"<{tag}>" if tag else ""))
            open_list = tag
        parts.append(html)
    parts.append(f"</{open_list}>" if open_list else "")
    body = "".join(parts) or '<p class="note">This file has no text to show.</p>'
    return page(DOC_STYLE, f'<article class="page">{body}</article>')


def render(path: Path, kind: str) -> str:
    return {"docx": _docx, "xlsx": _xlsx}[kind](path)


if __name__ == "__main__":
    with contextlib.redirect_stdout(sys.stderr):  # keep library chatter out of the page
        html = render(Path(sys.argv[1]), sys.argv[2])
    sys.stdout.buffer.write(html.encode())
