"""Upload gate: the bytes decide what a file is. The client's content type is never read."""

import io
import zipfile

from PIL import Image, ImageOps

from app.platform.config import settings

KINDS = {
    ".pdf": "pdf",
    ".docx": "docx",
    ".xlsx": "xlsx",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".webp": "image",
}
IMAGE_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}
OFFICE_MAIN_PART = {"docx": "word/document.xml", "xlsx": "xl/workbook.xml"}


class RejectedFile(ValueError):
    """The upload is refused; the message is safe to show the uploader."""


def sniff(data: bytes, name: str) -> str:
    """Return the kind (pdf, docx, xlsx, image) when the bytes really are what the name says, else raise."""
    ext = name[name.rfind(".") :].lower() if "." in name else ""
    kind = KINDS.get(ext)
    if kind is None:
        raise RejectedFile("Only PDF, Word (.docx), Excel (.xlsx) and PNG/JPEG/WebP images are supported.")
    if not data:
        raise RejectedFile("The file is empty.")
    if len(data) > settings.max_upload_bytes:
        raise RejectedFile(f"The file is larger than {settings.max_upload_bytes // 1_000_000} MB.")
    if kind == "pdf":
        if not data.startswith(b"%PDF-"):
            raise RejectedFile("This is not a PDF file.")
    elif kind == "image":
        try:
            image = Image.open(io.BytesIO(data))
        except Exception:
            raise RejectedFile("This is not a readable image.") from None
        if image.format != IMAGE_FORMATS[ext]:
            raise RejectedFile(f"This is not a {ext[1:].upper()} image.")
        if image.width * image.height > settings.max_image_pixels:
            raise RejectedFile("The image has too many pixels.")
    else:
        _check_office(data, kind)
    return kind


def _check_office(data: bytes, kind: str) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            members = z.infolist()
    except zipfile.BadZipFile:
        raise RejectedFile(f"This is not a .{kind} file.") from None
    names = {m.filename for m in members}
    if OFFICE_MAIN_PART[kind] not in names or "[Content_Types].xml" not in names:
        raise RejectedFile(f"This is not a .{kind} file.")
    if any(n.lower().endswith("vbaproject.bin") for n in names):
        raise RejectedFile("Files with macros are not accepted.")
    # Declared sizes; the parser reads no more than these, and it runs in a separate process with a timeout.
    if sum(m.file_size for m in members) > settings.max_unzipped_bytes:
        raise RejectedFile("The file unpacks to too much data.")


def clean_image(data: bytes) -> bytes:
    """Decode and re-encode, so only pixels survive: no metadata, nothing appended after the picture."""
    image = Image.open(io.BytesIO(data))
    fmt = image.format
    image = ImageOps.exif_transpose(image)  # phone photos: store them upright, so OCR reads them
    out = io.BytesIO()
    image.save(out, fmt, quality=95)
    return out.getvalue()
