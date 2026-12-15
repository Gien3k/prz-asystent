"""Odczyt pytania przez drogę prawną (answering/prawo.py): porównanie dwóch pojęć i okresy z własnych słów osoby.

O tym, czego dotyczy wiadomość, decyduje model (`dialog/rozumienie.py`, zasada A1): karty danych obok odpowiedzi
z przepisów (wykaz formularzy, metryczka programu, wyliczenie opłaty) przychodzą z operacji rozmowy — prośba łączona
„jak dostać IOS i jaki wniosek złożyć?” to dwa zadania. Flagi `Reading` zostają dla opisu sekcji karty przedmiotu
(operacja „przedmiot”), który idzie drogą prawną z kartą podaną przez operację.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .question import comparison_periods

# Porównanie dwóch pojęć: „Czym (się) różni (się) A od B?”, „Jaka jest różnica między A a B?”.
_CONCEPTS = (
    re.compile(r"\bczym\s+(?:się\s+)?różni\w*(?:\s+się)?\s+(.+?)\s+od\s+(.+?)\s*[?.!]*$", re.IGNORECASE),
    re.compile(r"\bróżnic\w*\s+(?:jest\s+|są\s+)?(?:po)?między\s+(.+?)\s+a\s+(.+?)\s*[?.!]*$", re.IGNORECASE),
)
SECTIONS = {"zaliczenie": "zaliczenie", "literatura": "literatura", "prowadzący": "prowadzący", "treści": "treści",
            "wymagania": "wymagania"}


@dataclass
class Reading:
    """Flagi pytania dla drogi prawnej: przy pytaniu o przepisy — tylko porównanie pojęć; przy opisie sekcji karty
    przedmiotu — przedmiot i sekcje (karta podana przez operację)."""

    text: str
    plain: bool = False
    candidate: bool = False
    cohort: str | None = None
    tool: str | None = None
    fee: bool = False
    fee_amount: bool = False
    person_courses: bool = False
    named_person: bool = False
    who_teaches: bool = False
    who_start: bool = False
    semester_list: bool = False
    semester: int | None = None
    listing: bool = False
    course_list: bool = False
    course: bool = False
    topics: bool = False
    download: bool = False
    matters: bool = False
    consultations: bool = False
    exams: bool = False
    concept: tuple[str, str] | None = None
    subject_intents: list[str] = field(default_factory=list)

    def intent(self) -> str | None:
        """Pytanie o przepisy nie wskazuje danych (karta danych tylko od operacji)."""
        return "przedmiot" if self.course else None


def concept_pair(text: str) -> tuple[str, str] | None:
    """Dwa porównywane pojęcia z pytania („urlop zdrowotny”, „urlopu nieuwarunkowanego”); None bez porównania."""
    for pattern in _CONCEPTS:
        if match := pattern.search(text.strip()):
            first, second = (part.strip(" ,") for part in match.groups())
            if len(first.split()) <= 8 and len(second.split()) <= 8:
                return first, second
    return None


def comparison(text: str, day: date) -> list:
    """Okresy porównania z własnych słów osoby pytającej („teraz a rok wcześniej”)."""
    return comparison_periods(text, day)


def read(text: str) -> Reading:
    """Pytanie dla drogi prawnej: porównanie dwóch pojęć z jego treści."""
    return Reading(text=text, concept=concept_pair(text))


def section_reading(text: str, section: str | None) -> Reading:
    """Opis sekcji karty przedmiotu przez model (operacja „przedmiot” z aspektem): flagi bez czytania pytania."""
    return Reading(text=text, plain=True, course=True, subject_intents=[section] if section in SECTIONS else [])
