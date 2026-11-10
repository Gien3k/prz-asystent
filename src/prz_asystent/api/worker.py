"""Kolejka pytań: jedna odpowiedź naraz, pozostałe pytania czekają z widoczną pozycją.

Karta graficzna i model obsługują jedno pytanie naraz (llama.cpp z `--parallel 1`), więc odpowiedzi przygotowuje
jeden wątek roboczy. Każde zadanie ma własną kolejkę zdarzeń asyncio: wątek wpisuje do niej pozycję w kolejce,
etapy, szkic i gotową odpowiedź, a endpoint SSE przekazuje je przeglądarce.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from ..answering.question import Turn

log = logging.getLogger(__name__)


@dataclass(eq=False)
class Job:
    question: str
    day: date | None
    cohort: str | None
    history: list[Turn]
    loop: asyncio.AbstractEventLoop
    events: asyncio.Queue = field(default_factory=asyncio.Queue)
    owner: str | None = None  # konto, do którego historii trafi wymiana
    conversation: str | None = None  # rozmowa w historii (brak: aplikacja bez logowania)
    profile: Any = None  # profil studiów z USOS (prz_asystent.profile.Profile) albo None
    chosen: bool = False  # pytanie z dawnego przycisku wyboru (pełne pytanie)
    state: dict[str, Any] | None = None  # stan rozmowy z poprzedniej odpowiedzi (`stan`)
    action: dict[str, Any] | None = None  # akcja przycisku (łatka stanu) — wtedy pytanie to napis przycisku

    def emit(self, event: str, data: dict[str, Any]) -> None:
        """Zdarzenie dla przeglądarki; bezpieczne z wątku roboczego."""
        try:
            self.loop.call_soon_threadsafe(self.events.put_nowait, (event, data))
        except RuntimeError:
            # Pętla zdarzeń już zamknięta (zatrzymanie serwera): nikt nie czeka na zdarzenie, a wyjątek zatrzymałby
            # wątek roboczy i kolejka przestałaby obsługiwać pytania.
            log.debug("Pominięto zdarzenie %s: pętla zdarzeń zamknięta", event)


class Worker:
    def __init__(self, answer: Callable[[Job], dict[str, Any]]) -> None:
        """`answer(job)` przygotowuje odpowiedź (wysyłając po drodze etapy i szkic) i zwraca ją jako słownik JSON."""
        self._answer = answer
        self._jobs: list[Job] = []  # pierwsze zadanie jest w trakcie, pozostałe czekają
        self._busy = False
        self._stopped = False
        self._condition = threading.Condition()
        self._thread = threading.Thread(target=self._run, name="odpowiedzi", daemon=True)
        self._thread.start()

    @property
    def waiting(self) -> int:
        with self._condition:
            return len(self._jobs)

    def holds(self, job: Job) -> bool:
        """Czy zadanie jeszcze czeka albo właśnie powstaje na nie odpowiedź."""
        with self._condition:
            return job in self._jobs

    def submit(self, job: Job) -> None:
        with self._condition:
            self._jobs.append(job)
            self._announce()
            self._condition.notify()

    def withdraw(self, job: Job) -> None:
        """Usuwa zadanie, które jeszcze czeka (osoba pytająca zamknęła stronę); trwającego nie przerywa."""
        with self._condition:
            if job in self._jobs and not (self._busy and self._jobs[0] is job):
                self._jobs.remove(job)
                self._announce()

    def stop(self) -> None:
        with self._condition:
            self._stopped = True
            self._condition.notify_all()

    def _announce(self) -> None:
        """Każdemu zadaniu: ile pytań jest przed nim (0 — odpowiedź właśnie powstaje). Wołane pod blokadą."""
        for position, job in enumerate(self._jobs):
            job.emit("kolejka", {"przed": position})

    def _run(self) -> None:
        while True:
            with self._condition:
                while not self._jobs and not self._stopped:
                    self._condition.wait()
                if self._stopped:
                    return
                job, self._busy = self._jobs[0], True
            try:
                job.emit("odpowiedz", self._answer(job))
            except Exception:  # błąd jednego pytania nie może zatrzymać kolejki
                log.exception("Nie udało się przygotować odpowiedzi")
                job.emit("blad", {"komunikat": "Nie udało się przygotować odpowiedzi. Spróbuj zadać pytanie jeszcze "
                                               "raz za chwilę."})
            finally:
                with self._condition:
                    self._jobs.remove(job)
                    self._busy = False
                    self._announce()
                job.emit("koniec", {})
