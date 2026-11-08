"""Ocena samego wyszukiwania (Etap 6): wyniki wyszukiwania w roli odpowiedzi, bez udziału modelu językowego.

Jak w punkcie odniesienia, „cytaty” to trzy pierwsze wyniki, a „tekst odpowiedzi” — ich treść. Dopytanie o rocznik
wynika z wyszukiwania: trafne przepisy zależą od cyklu kształcenia, a pytający go nie podał.
"""

from __future__ import annotations

import time
from datetime import date

from ..retrieval.search import Searcher
from .metrics import Answer


class SearchSystem:
    name = "wyszukiwanie"

    def __init__(self, searcher: Searcher | None = None) -> None:
        self.searcher = searcher or Searcher()
        self.scores: dict[str, float | None] = {}  # pytanie → najwyższa ocena rerankera (materiał do progu odmowy)

    def answer(self, question: str, as_of: date, cohort: str | None) -> Answer:
        start = time.perf_counter()
        result = self.searcher.search(question, as_of, cohort)
        self.scores[question] = result.best_score
        hits = [(hit.entry.work, hit.entry.unit) for hit in result.hits]
        context = [(hit.entry.work, hit.entry.unit) for hit in result.context]
        upcoming = [(hit.entry.work, hit.entry.unit) for hit in result.hits + result.context if hit.upcoming]
        return Answer(
            text="\n".join(hit.entry.text for hit in result.hits[:3]), cited=hits[:3], retrieved=hits + context,
            asked_cohort=result.needs_cohort, seconds=time.perf_counter() - start, upcoming=upcoming,
        )
