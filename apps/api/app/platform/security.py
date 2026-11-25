"""The same-site check every write goes through (applied app-wide in app.main)."""

from fastapi import HTTPException, Request

from app.platform.config import settings


def same_site_writes(request: Request) -> None:
    """A page on any other site can send a form POST here without a CORS preflight (an upload is one), which would
    let it plant documents in the knowledge base. Browsers always send Origin on such requests, so refuse a
    write whose Origin is not the web app. Requests without Origin (curl, tests) are not from a browser page."""
    origin = request.headers.get("origin")
    if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin != settings.web_origin:
        raise HTTPException(403, "Cross-site request refused.")
