"""Stop one caller from using up the model quota. In memory: one replica only."""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request


class RateLimit:
    def __init__(self, limit: int, seconds: float, clock=time.monotonic):
        self.limit, self.seconds, self.clock = limit, seconds, clock
        self.calls: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, caller: str) -> bool:
        now, calls = self.clock(), self.calls[caller]
        while calls and now - calls[0] >= self.seconds:
            calls.popleft()
        if len(calls) >= self.limit:
            return False
        calls.append(now)
        return True

    def __call__(self, request: Request) -> None:
        if not self.allow(request.client.host if request.client else "unknown"):
            raise HTTPException(429, "Too many tickets, try again in a minute")
