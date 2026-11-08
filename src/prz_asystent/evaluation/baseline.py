"""Naiwny punkt odniesienia: BM25 po słowach obecnego brzmienia, bez dat, roczników i form podstawowych.

Tak działa „zwykły RAG” z pierwszej analizy projektu; Etap 6 ma go wyraźnie poprawić.
"""

from __future__ import annotations

import math
import re
import sqlite3
import time
from collections import Counter, defaultdict
from datetime import date

from .metrics import Answer

_TOKEN = re.compile(r"\w{3,}")
_K1, _B = 1.5, 0.75


class BaselineSystem:
    name = "bm25-naiwny"

    def __init__(self, db: sqlite3.Connection) -> None:
        rows = db.execute(
            "SELECT work, unit, text FROM provisions WHERE kind = 'przepis' AND status != 'po_zmianie' "
            "AND valid_to IS NULL AND cycle IS NULL"
        ).fetchall()
        self.units = [(row[0], row[1]) for row in rows]
        self.texts = [row[2] for row in rows]
        self.lengths = []
        self.postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for index, text in enumerate(self.texts):
            counts = Counter(_tokens(text))
            self.lengths.append(sum(counts.values()))
            for token, count in counts.items():
                self.postings[token].append((index, count))
        self.average = sum(self.lengths) / len(self.lengths)

    def answer(self, question: str, as_of: date, cohort: str | None) -> Answer:
        start = time.perf_counter()
        scores: dict[int, float] = defaultdict(float)
        for token in set(_tokens(question)):
            postings = self.postings.get(token, [])
            if not postings:
                continue
            idf = math.log(1 + (len(self.texts) - len(postings) + 0.5) / (len(postings) + 0.5))
            for index, count in postings:
                norm = count + _K1 * (1 - _B + _B * self.lengths[index] / self.average)
                scores[index] += idf * count * (_K1 + 1) / norm
        ranked = sorted(scores, key=scores.get, reverse=True)[:10]
        retrieved = [self.units[index] for index in ranked]
        text = self.texts[ranked[0]] if ranked else ""
        return Answer(text=text, cited=retrieved[:3], retrieved=retrieved, seconds=time.perf_counter() - start)


def _tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())
