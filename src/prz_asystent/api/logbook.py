"""Dziennik zapytań do diagnostyki (jeden plik JSON Lines na miesiąc w data/logs).

Zapisujemy pytanie, dzień, rodzaj odpowiedzi, cytowane przepisy, ocenę weryfikatora, niezgodności i czasy etapów.
Nie zapisujemy danych identyfikujących: adresu IP, przeglądarki ani identyfikatora rozmowy. Treść pytania może
jednak zawierać dane, które ktoś sam wpisał — dlatego dziennik nie wychodzi poza serwer.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime
from pathlib import Path

from ..answering.assistant import Response

LOG_DIR = Path("data/logs")


class Logbook:
    def __init__(self, directory: Path = LOG_DIR) -> None:
        self.directory = directory
        self._lock = threading.Lock()

    def write(self, response: Response) -> None:
        now = datetime.now()
        row = {
            "czas": now.isoformat(timespec="minutes"),
            "pytanie": response.question,
            "pytanie_rozumiane": response.asked if response.asked != response.question else None,
            "dzien": response.day.isoformat(),
            "rocznik": response.cohort,
            "rodzaj": response.kind,
            "cytowane": [f"{c.source.hit.entry.work} {c.source.hit.entry.unit}" for c in response.citations],
            "ostrzezenia": len(response.warnings),
            "trafnosc_wynikow": response.relevance,
            "niezgodnosci": response.problems,
            "czasy": response.seconds,
        }
        with self._lock:
            self.directory.mkdir(parents=True, exist_ok=True)
            with (self.directory / f"zapytania-{now:%Y-%m}.jsonl").open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
