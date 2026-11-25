"""Text extraction: a stored file becomes a list of (page number or None, text). Formulas and macros never run.

Run as `python -m app.features.sources.ingest.extract <path> <kind>` it prints the result as JSON; isolation.py
uses that to parse each upload in a separate process it can kill.
"""

import contextlib
import json
import sys
from pathlib import Path

Pages = list[tuple[int | None, str]]


def extract(path: Path, kind: str) -> Pages:
    pages = {"pdf": _pdf, "docx": _docx, "xlsx": _xlsx, "image": _image}[kind](path)
    return [(page, text.replace("\x00", "")) for page, text in pages]  # Postgres text cannot hold NUL


def _pdf(path: Path) -> Pages:
    from pypdf import PdfReader

    # ponytail: text layer only, a scanned PDF yields no text and is marked failed; OCR its page images if needed
    return [(number, page.extract_text() or "") for number, page in enumerate(PdfReader(path).pages, 1)]


def _docx(path: Path) -> Pages:
    from docx import Document
    from docx.table import Table

    blocks = []
    for block in Document(str(path)).iter_inner_content():
        if isinstance(block, Table):
            blocks.append("\n".join(" | ".join(cell.text for cell in row.cells) for row in block.rows))
        elif block.text.strip():
            heading = block.style is not None and block.style.name.startswith(("Heading", "Title"))
            blocks.append(f"# {block.text}" if heading else block.text)
    return [(None, "\n\n".join(blocks))]


def _xlsx(path: Path) -> Pages:
    from openpyxl import load_workbook

    # read_only streams rows; data_only reads the values Excel saved, so no formula is ever evaluated.
    # A file object, because openpyxl refuses a path without an .xlsx extension (stored names have none).
    with path.open("rb") as f:
        book = load_workbook(f, read_only=True, data_only=True)
        sheets = []
        for sheet in book.worksheets:
            rows = (" | ".join(str(v) for v in row if v is not None) for row in sheet.iter_rows(values_only=True))
            sheets.append((None, f"# {sheet.title}\n\n" + "\n".join(filter(None, rows))))
        book.close()
        return sheets


def _image(path: Path) -> Pages:
    from rapidocr import RapidOCR

    # the default models ship inside the package (checked by sha256), so nothing is downloaded
    return [(None, "\n".join(RapidOCR()(str(path)).txts or ()))]


if __name__ == "__main__":
    with contextlib.redirect_stdout(sys.stderr):  # keep library chatter out of the JSON
        pages = extract(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(pages))
