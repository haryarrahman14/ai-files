"""The chat rate limit: a fixed one-minute window per client IP."""

import time
from collections import Counter

from fastapi import HTTPException, Request

from app.platform.config import settings

# ponytail: per-process counters, and behind a proxy every client shares its IP; move to Redis (and trust
# X-Forwarded-For from the proxy only) when there is more than one instance
_window = [0, Counter()]


def rate_limit(request: Request) -> None:
    minute = int(time.time() // 60)
    if _window[0] != minute:
        _window[:] = [minute, Counter()]
    ip = request.client.host if request.client else ""
    _window[1][ip] += 1
    if _window[1][ip] > settings.chat_rate_per_min:
        raise HTTPException(429, "Too many messages; wait a minute and try again.")
