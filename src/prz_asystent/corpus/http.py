"""Klient HTTP do pobierania źródeł: stały User-Agent, odstęp między zapytaniami i ponowienia."""

from __future__ import annotations

import time

import httpx

USER_AGENT = "prz-asystent/0.1 (asystent regulaminow PRz; projekt niekomercyjny)"
_RETRY_STATUSES = {429, 500, 502, 503, 504}


class PoliteClient:
    def __init__(self, min_interval_s: float = 1.0, timeout_s: float = 60.0, attempts: int = 3) -> None:
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=timeout_s, follow_redirects=True
        )
        self._min_interval_s = min_interval_s
        self._attempts = attempts
        self._last_request = 0.0

    def get(self, url: str) -> httpx.Response:
        for attempt in range(1, self._attempts + 1):
            wait = self._min_interval_s - (time.monotonic() - self._last_request)
            if wait > 0:
                time.sleep(wait)
            self._last_request = time.monotonic()
            try:
                response = self._client.get(url)
            except httpx.TransportError:
                if attempt == self._attempts:
                    raise
                continue
            if response.status_code in _RETRY_STATUSES and attempt < self._attempts:
                time.sleep(2 * attempt)
                continue
            response.raise_for_status()
            return response
        raise AssertionError("pętla zawsze kończy się zwrotem albo wyjątkiem")

    def close(self) -> None:
        self._client.close()
