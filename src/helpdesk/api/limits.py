"""Stop one caller from using up the model quota. In memory: one replica only."""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request


def client_ip(request: Request) -> str:
    """Behind Azure the connection comes from its proxy, which adds the real
    address at the END of X-Forwarded-For. Earlier entries can be faked."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


class RateLimit:
    def __init__(self, limit: int, seconds: float, clock=time.monotonic):
        self.limit, self.seconds, self.clock = limit, seconds, clock
        self.calls: dict[str, deque[float]] = defaultdict(deque)

    def _recent(self, caller: str) -> deque[float]:
        now, calls = self.clock(), self.calls[caller]
        while calls and now - calls[0] >= self.seconds:
            calls.popleft()
        return calls

    def full(self, caller: str) -> bool:
        return len(self._recent(caller)) >= self.limit

    def allow(self, caller: str) -> bool:
        calls = self._recent(caller)
        if len(calls) >= self.limit:
            return False
        calls.append(self.clock())
        return True

    def __call__(self, request: Request) -> None:
        if not self.allow(client_ip(request)):
            raise HTTPException(429, "Too many tickets, try again in a minute")
