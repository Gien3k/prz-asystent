"""Ocena pełnych odpowiedzi (Etap 7): analiza pytania, wyszukiwanie i odpowiedź Bielika.

Rocznik nie jest przekazywany osobno: system odczytuje go z treści pytania, tak jak w aplikacji (pytania testowe
o rocznik zawierają go w treści, np. „zaczynam studia w tym roku”). Dzień `stan_na` odpowiada dniu wybranemu
w aplikacji; data podana w pytaniu ma pierwszeństwo.
"""

from __future__ import annotations

import time
from datetime import date

from ..answering.assistant import Assistant, Response
from .metrics import Answer


class AnswerSystem:
    name = "odpowiedzi"

    def __init__(self, assistant: Assistant | None = None) -> None:
        self.assistant = assistant or Assistant()
        self.responses: dict[str, Response] = {}  # pytanie → odpowiedź (do raportu z przykładami)

    def answer(self, question: str, as_of: date, cohort: str | None) -> Answer:
        start = time.perf_counter()
        response = self.responses[question] = self.assistant.ask(question, as_of)
        result = response.search
        retrieved = [(hit.entry.work, hit.entry.unit) for hit in (result.hits + result.context if result else [])]
        cited = [(c.source.hit.entry.work, c.source.hit.entry.unit) for c in response.citations]
        upcoming = [(c.source.hit.entry.work, c.source.hit.entry.unit) for c in response.citations
                    if c.source.hit.upcoming]
        if result:
            upcoming += [(hit.entry.work, hit.entry.unit) for hit in result.hits + result.context if hit.upcoming]
        # Pod odpowiedzią osoba pytająca widzi też potwierdzone cytaty, więc fragmenty kluczowe liczymy z obu.
        shown = "\n".join([response.text, *(c.quote for c in response.citations if c.quote)])
        # Błąd modelu liczymy jak odmowę: przy pytaniu z odpowiedzią to zbędna odmowa.
        return Answer(text=shown, cited=cited, retrieved=retrieved, refused=response.kind in ("odmowa", "blad"),
                      asked_cohort=response.kind == "dopytanie", seconds=time.perf_counter() - start,
                      upcoming=upcoming)

    def details(self, question: str) -> dict:
        """Odpowiedź w postaci do przeglądu: rodzaj, tekst, podstawa z cytatami, ostrzeżenia, niezgodności, czasy."""
        response = self.responses[question]
        return {
            "rodzaj": response.kind, "tekst": response.text, "dzien": response.day, "rocznik": response.cohort,
            "podstawa": [{"przepis": c.source.heading, "cytat": c.quote} for c in response.citations],
            "przyjeto": response.notes, "ostrzezenia": response.warnings, "niezgodnosci": response.problems,
            "trafnosc_wynikow": response.relevance,
            "czas": response.seconds,
        }
