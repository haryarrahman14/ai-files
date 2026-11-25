"""Builders for real upload files, a fake model, and small helpers for the HTTP tests."""

import io
import json
import re
import zipfile
import zlib

from docx import Document
from openpyxl import Workbook
from PIL import Image, ImageDraw, ImageFont

from app.features.chat.prompt import FOLLOW_UP

EMBED_DIM = 1024  # bge-m3; the chunks.embedding column has this size


def docx_bytes(*paragraphs: str, table: list[list[str]] | None = None) -> bytes:
    doc = Document()
    for p in paragraphs:
        doc.add_paragraph(p)
    if table:
        t = doc.add_table(rows=len(table), cols=len(table[0]))
        for r, row in enumerate(table):
            for c, value in enumerate(row):
                t.cell(r, c).text = value
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def xlsx_bytes(rows: list[list], sheet: str = "Harga") -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def pdf_bytes(text: str) -> bytes:
    """A one-page PDF with a real text layer. `text` must not contain parentheses."""
    stream = f"BT /F1 24 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R"
        b" /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for offset in offsets:
        out += b"%010d 00000 n \n" % offset
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)


def png_bytes(text: str | None = None, size: tuple[int, int] = (900, 200)) -> bytes:
    img = Image.new("RGB", size, "white")
    if text:
        ImageDraw.Draw(img).text((30, 60), text, fill="black", font=ImageFont.load_default(size=48))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def zip_bytes(members: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
    return buf.getvalue()


def with_member(archive: bytes, name: str, data: bytes) -> bytes:
    """Return a copy of a docx/xlsx with one extra file inside it."""
    buf = io.BytesIO(archive)
    with zipfile.ZipFile(buf, "a", zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, data)
    return buf.getvalue()


def bow(text: str) -> list[float]:
    """Deterministic stand-in for an embedding: texts that share words get similar vectors."""
    v = [0.0] * EMBED_DIM
    for word in re.findall(r"\w+", text.lower()):
        v[zlib.crc32(word.encode()) % EMBED_DIM] += 1.0
    norm = sum(x * x for x in v) ** 0.5
    if not norm:
        v[1] = 1.0
        return v
    return [x / norm for x in v]


class FakeLLM:
    """Stands in for app.platform.llm: records every chat call and replays `reply` as the token stream."""

    def __init__(self) -> None:
        self.reply = ["Refund diproses ", "paling lama 7 hari kerja."]
        self.calls: list[list[dict]] = []
        self.blind = False  # True: every text embeds to the same vector, so vector search cannot tell chunks apart
        self.planted = ["ZX-7731"]  # the upload guard says YA to any text holding one of these
        self.standalone: str | None = None  # what the rewrite returns; None = the follow-up unchanged
        self.rewrites: list[list[dict]] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if self.blind:
            return [[1.0] + [0.0] * (EMBED_DIM - 1) for _ in texts]
        return [bow(t) for t in texts]

    async def complete(self, messages: list[dict]) -> str:
        """The guard's yes/no question. Kept out of `calls`, which counts chat answers only."""
        return "YA" if any(marker in messages[-1]["content"] for marker in self.planted) else "TIDAK"

    async def rewrite(self, messages: list[dict]) -> str:
        """The follow-up rewrite. Kept out of `calls` too; `rewrites` counts it."""
        self.rewrites.append(messages)
        return self.standalone if self.standalone is not None else messages[-1]["content"].rsplit(FOLLOW_UP, 1)[-1]

    async def stream(self, messages: list[dict]):
        self.calls.append(messages)
        for token in self.reply:
            yield token


async def upload(client, name: str, data: bytes):
    return await client.post("/sources", files={"file": (name, data, "application/octet-stream")})


async def new_room(client) -> str:
    r = await client.post("/rooms")
    assert r.status_code == 201, r.text
    return r.json()["id"]


class Reply:
    """A parsed server-sent-event response from POST /rooms/{id}/messages."""

    def __init__(self, response) -> None:
        self.status = response.status_code
        self.events: list[tuple[str, object]] = []
        if self.status != 200:
            return
        assert response.headers["content-type"].startswith("text/event-stream")
        for block in response.text.strip().split("\n\n"):
            fields = dict(line.split(": ", 1) for line in block.split("\n"))
            self.events.append((fields["event"], json.loads(fields["data"])))

    @property
    def text(self) -> str:
        return "".join(data for event, data in self.events if event == "token")

    @property
    def done(self) -> dict:
        assert self.events[-1][0] == "done", "the stream must end with a done event"
        return self.events[-1][1]


async def ask(client, room_id: str, content: str) -> Reply:
    return Reply(await client.post(f"/rooms/{room_id}/messages", json={"content": content}))
