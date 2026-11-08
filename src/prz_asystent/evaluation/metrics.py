"""Miary jakości odpowiedzi na pytania testowe."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from statistics import mean

from .dataset import Question

Unit = tuple[str, str]  # (dzieło, id przepisu)


@dataclass
class Answer:
    """Odpowiedź ocenianego systemu na jedno pytanie."""

    text: str
    cited: list[Unit] = field(default_factory=list)  # przepisy wskazane jako podstawa odpowiedzi
    retrieved: list[Unit] = field(default_factory=list)  # przepisy przekazane modelowi, od najtrafniejszego
    refused: bool = False  # system odpowiedział, że w dokumentach nie ma podstawy
    asked_cohort: bool = False  # system dopytał o rocznik
    seconds: float = 0.0
    upcoming: list[Unit] = field(default_factory=list)  # przepisy oznaczone jako „jeszcze nie obowiązuje”


def covers(found: Unit, wanted: Unit) -> bool:
    """Ten sam przepis albo jeden jest częścią drugiego (np. „§54” i „§54/ust3”)."""
    if found[0] != wanted[0]:
        return False
    a, b = found[1].replace("@po_zmianie", "@"), wanted[1].replace("@po_zmianie", "@")
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def same_paragraph(found: Unit, wanted: Unit) -> bool:
    """Ten sam paragraf albo artykuł: „§54/ust2” i „§54/ust3”, „zal24/§2/ust1” i „zal24/§2/ust3”."""
    return found[0] == wanted[0] and _paragraph(found[1]) == _paragraph(wanted[1])


def _paragraph(unit: str) -> str:
    parts = unit.replace("@po_zmianie", "").split("/")
    top = next((i for i, part in enumerate(parts) if part.startswith(("§", "art"))), len(parts) - 1)
    return "/".join(parts[: top + 1])


def score(question: Question, answer: Answer, versions_ok: bool | None = None,
          retrieved_ok: bool | None = None) -> dict[str, float | None]:
    """Miary jednego pytania. `versions_ok`: cytowane przepisy obowiązują w dniu pytania; `retrieved_ok`: to samo dla
    pierwszej dziesiątki wyników wyszukiwania (przyszłe brzmienia dozwolone, jeśli są tak oznaczone)."""
    gold = [(item.dzielo, item.jednostka) for item in question.przepisy]
    accepted = gold + [(item.dzielo, item.jednostka) for item in question.dopuszczalne]  # trafne, choć niewymagane
    expected = question.zachowanie
    behaved = {
        "odmowa": answer.refused,
        "dopytaj_o_rocznik": answer.asked_cohort,
        "odpowiedz": not answer.refused and not answer.asked_cohort,
    }[expected]
    text = _norm(answer.text)
    return {
        "trafnosc_wyszukiwania@10": _share(gold, answer.retrieved[:10]) if gold else None,
        "mrr@10": _reciprocal_rank(gold, answer.retrieved[:10]) if gold else None,
        "wyniki_obowiazujace": None if retrieved_ok is None else float(retrieved_ok),
        "precyzja_cytatow": (
            sum(any(covers(cited, wanted) for wanted in accepted) for cited in answer.cited) / len(answer.cited)
            if gold and answer.cited else (0.0 if gold else None)
        ),
        # Łagodniej: inny ustęp tego samego paragrafu co wzorcowy przepis to kontekst, nie błąd.
        "precyzja_cytatow_paragraf": (
            sum(any(covers(cited, wanted) or same_paragraph(cited, wanted) for wanted in accepted)
                for cited in answer.cited) / len(answer.cited)
            if gold and answer.cited else (0.0 if gold else None)
        ),
        "kompletnosc_cytatow": _share(gold, answer.cited) if gold else None,
        "fragmenty_kluczowe": (
            sum(_norm(keyword) in text for keyword in question.kluczowe) / len(question.kluczowe)
            if question.kluczowe and expected == "odpowiedz" else None
        ),
        "zachowanie": float(behaved),
        "wlasciwa_wersja": None if versions_ok is None else float(versions_ok),
        "czas_s": answer.seconds,
    }


def aggregate(rows: list[dict[str, float | None]]) -> dict[str, float | None]:
    """Średnie miar z pominięciem pytań, w których dana miara nie ma zastosowania."""
    names = rows[0].keys() if rows else []
    return {name: _mean([row[name] for row in rows]) for name in names}


def _share(gold: list[Unit], found: list[Unit]) -> float:
    return sum(any(covers(item, wanted) for item in found) for wanted in gold) / len(gold)


def _reciprocal_rank(gold: list[Unit], found: list[Unit]) -> float:
    """1 / miejsce pierwszego wyniku pokrywającego któryś wzorcowy przepis (0, gdy żadnego nie ma)."""
    return next((1 / place for place, item in enumerate(found, start=1)
                 if any(covers(item, wanted) for wanted in gold)), 0.0)


def _mean(values: list[float | None]) -> float | None:
    present = [value for value in values if value is not None]
    return mean(present) if present else None


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()
