"""Ocena odpowiedzi systemu z kontrolą w bazie wersji: czy przepis obowiązywał w dniu pytania.

Kontrole czytają bazę bezpośrednio, niezależnie od kodu wyszukiwania, który sprawdzają.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Protocol

from . import metrics
from .dataset import Question
from .metrics import Answer, Unit


class System(Protocol):
    name: str

    def answer(self, question: str, as_of: date, cohort: str | None) -> Answer: ...


def evaluate(db: sqlite3.Connection, system: System, questions: list[Question]) -> list[tuple[Question, Answer, dict]]:
    """Odpowiedzi systemu na pytania i ich miary."""
    results = []
    for question in questions:
        answer = system.answer(question.pytanie, question.stan_na, question.rocznik)
        scores = metrics.score(question, answer, versions_ok(db, answer, question), retrieved_ok(db, answer, question))
        results.append((question, answer, scores))
    return results


def rows_at(db: sqlite3.Connection, work: str, unit: str, day: date, cycle: str | None,
            exact: bool = False) -> list[sqlite3.Row]:
    """Wersje przepisu (a bez `exact` — także jego części) obowiązujące w dniu `day` i w cyklu kształcenia `cycle`."""
    query = ("SELECT text FROM provisions WHERE work = ? AND (valid_from IS NULL OR valid_from <= ?) "
             "AND (valid_to IS NULL OR valid_to > ?) AND (cycle IS NULL OR cycle = ?)")
    params: list = [work, day.isoformat(), day.isoformat(), cycle]
    if exact:
        query += " AND unit = ?"
        params.append(unit)
    else:
        query += " AND (unit = ? OR unit LIKE ?)"
        params += [unit, f"{unit}/%"]
    return db.execute(query, params).fetchall()


def versions_ok(db: sqlite3.Connection, answer: Answer, question: Question) -> bool | None:
    """Czy wszystkie cytowane przepisy obowiązywały w dniu pytania (i w roczniku osoby pytającej)."""
    return _all_in_force(db, answer.cited, answer, question)


def retrieved_ok(db: sqlite3.Connection, answer: Answer, question: Question) -> bool | None:
    """To samo dla pierwszej dziesiątki wyników wyszukiwania."""
    return _all_in_force(db, answer.retrieved[:10], answer, question)


def _all_in_force(db: sqlite3.Connection, units: list[Unit], answer: Answer, question: Question) -> bool | None:
    """Przepis oznaczony jako „jeszcze nie obowiązuje” jest dozwolony, jeśli rzeczywiście został przyjęty do dnia
    pytania, a zacznie obowiązywać później."""
    if not units:
        return None

    def ok(work: str, unit: str) -> bool:
        if rows_at(db, work, unit, question.stan_na, question.rocznik, exact=True):
            return True
        return (work, unit) in answer.upcoming and _announced(db, work, unit, question.stan_na)

    return all(ok(work, unit) for work, unit in units)


def _announced(db: sqlite3.Connection, work: str, unit: str, day: date) -> bool:
    return db.execute(
        "SELECT 1 FROM provisions p JOIN documents d ON d.id = p.document "
        "WHERE p.work = ? AND p.unit = ? AND p.valid_from > ? AND d.act_date <= ?",
        (work, unit, day.isoformat(), day.isoformat()),
    ).fetchone() is not None
