"""Simple per-minute limits, kept in memory by each running copy of the app."""

import threading
import time

from fastapi import HTTPException, Request

from app.config import get_settings


class RateLimiter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._minute = 0
        self._counts: dict[tuple[str, str], int] = {}

    def check(self, name: str, who: str, per_minute: int) -> None:
        minute = int(time.time() // 60)
        with self._lock:
            if minute != self._minute:
                self._minute = minute
                self._counts.clear()
            count = self._counts.get((name, who), 0) + 1
            self._counts[(name, who)] = count
        if count > per_minute:
            raise HTTPException(429, "Too many requests. Try again in a minute.")


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    """The visitor's address. Only the part of X-Forwarded-For our own host added is trusted."""
    hops = get_settings().trusted_proxy_hops
    forwarded = [part.strip() for part in request.headers.get("x-forwarded-for", "").split(",")]
    if hops and len(forwarded) >= hops and forwarded[-hops]:
        return forwarded[-hops]
    return request.client.host if request.client else "unknown"
