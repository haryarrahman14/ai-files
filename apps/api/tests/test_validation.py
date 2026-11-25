"""Upload gate: a file is accepted only when its bytes are what its name claims, and it is safe to parse."""

import io

import pytest
from PIL import Image

from app.features.sources.ingest.validation import RejectedFile, clean_image, sniff
from app.platform.config import settings

from support import docx_bytes, pdf_bytes, png_bytes, with_member, xlsx_bytes, zip_bytes


@pytest.mark.parametrize(
    ("name", "data", "kind"),
    [
        ("kebijakan.pdf", pdf_bytes("Refund 7 hari"), "pdf"),
        ("FAQ.DOCX", docx_bytes("Halo"), "docx"),
        ("harga.xlsx", xlsx_bytes([["Produk", "Harga"]]), "xlsx"),
        ("brosur.png", png_bytes(), "image"),
    ],
)
def test_accepts_supported_files(name, data, kind):
    assert sniff(data, name) == kind


def test_accepts_jpeg_and_webp():
    for fmt, ext in (("JPEG", "jpg"), ("JPEG", "jpeg"), ("WEBP", "webp")):
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), "white").save(buf, fmt)
        assert sniff(buf.getvalue(), f"foto.{ext}") == "image"


def test_rejects_executable_renamed_to_pdf():
    with pytest.raises(RejectedFile):
        sniff(b"MZ\x90\x00" + b"\x00" * 200, "invoice.pdf")


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("gambar.pdf", png_bytes()),
        ("dokumen.xlsx", docx_bytes("Halo")),
        ("tabel.docx", xlsx_bytes([["a"]])),
        ("foto.png", pdf_bytes("Halo")),
    ],
)
def test_rejects_content_that_does_not_match_the_extension(name, data):
    with pytest.raises(RejectedFile):
        sniff(data, name)


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("catatan.txt", b"halo"),
        ("logo.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'),
        ("halaman.html", b"<html><script>alert(1)</script></html>"),
        ("arsip.zip", zip_bytes({"a.txt": b"halo"})),
        ("makro.docm", docx_bytes("Halo")),
        ("tanpa-ekstensi", pdf_bytes("Halo")),
        ("kosong.pdf", b""),
    ],
)
def test_rejects_unsupported_or_empty_files(name, data):
    with pytest.raises(RejectedFile):
        sniff(data, name)


def test_rejects_office_file_carrying_macros():
    with pytest.raises(RejectedFile):
        sniff(with_member(docx_bytes("Halo"), "word/vbaProject.bin", b"\x00" * 64), "laporan.docx")


def test_rejects_zip_bomb(monkeypatch):
    monkeypatch.setattr(settings, "max_unzipped_bytes", 1_000_000)
    bomb = with_member(docx_bytes("Halo"), "word/media/pad.bin", b"\x00" * 5_000_000)
    assert len(bomb) < 100_000, "the fixture must be small on disk and large once unpacked"
    with pytest.raises(RejectedFile):
        sniff(bomb, "laporan.docx")


def test_rejects_file_over_the_size_limit(monkeypatch):
    monkeypatch.setattr(settings, "max_upload_bytes", 100)
    with pytest.raises(RejectedFile):
        sniff(pdf_bytes("Refund 7 hari"), "kebijakan.pdf")


def test_rejects_image_with_too_many_pixels(monkeypatch):
    monkeypatch.setattr(settings, "max_image_pixels", 1_000)
    with pytest.raises(RejectedFile):
        sniff(png_bytes(size=(100, 100)), "besar.png")


def test_clean_image_drops_anything_hidden_after_the_picture():
    polyglot = png_bytes(size=(20, 20)) + b"<script>alert(document.cookie)</script>"
    cleaned = clean_image(polyglot)
    assert b"<script>" not in cleaned
    assert Image.open(io.BytesIO(cleaned)).size == (20, 20)
