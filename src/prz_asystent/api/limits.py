"""Limit pytań z jednego adresu: serwer z kartą graficzną jest współdzielony, a jedno pytanie zajmuje go kilka sekund.

Adresy są tylko w pamięci procesu (do końca okna limitu) i nie trafiają do dziennika zapytań.
"""

from __future__ import annotations

import math
import time
from collections import deque
from collections.abc import Callable

from fastapi import Request


class RateLimiter:
    """Najwyżej `limit` pytań w oknie `window_s` sekund z jednego klucza (adresu); `limit` 0 wyłącza limit."""

    def __init__(self, limit: int, window_s: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.limit, self.window_s, self.clock = limit, window_s, clock
        self.calls: dict[str, deque[float]] = {}

    def wait(self, key: str) -> float | None:
        """Zapisuje pytanie i zwraca None albo — gdy limit jest wyczerpany — ile sekund trzeba poczekać."""
        if self.limit <= 0:
            return None
        now = self.clock()
        self._forget(now)
        calls = self.calls.setdefault(key, deque())
        if len(calls) >= self.limit:
            return calls[0] + self.window_s - now
        calls.append(now)
        return None

    def _forget(self, now: float) -> None:
        for key in list(self.calls):
            calls = self.calls[key]
            while calls and calls[0] <= now - self.window_s:
                calls.popleft()
            if not calls:
                del self.calls[key]


def client_key(request: Request, trust_forwarded_for: bool) -> str:
    """Adres pytającego; za zaufanym serwerem pośredniczącym (nginx) — pierwszy adres z X-Forwarded-For."""
    if trust_forwarded_for and (forwarded := request.headers.get("x-forwarded-for")):
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "nieznany"


def minutes(seconds: float) -> str:
    """„za 1 minutę”, „za 4 minuty”, „za 12 minut”."""
    count = max(1, math.ceil(seconds / 60))
    if count == 1:
        return "za 1 minutę"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return f"za {count} minuty"
    return f"za {count} minut"
