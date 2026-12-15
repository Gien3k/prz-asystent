"""Język odpowiedzi (reports/plan-prawdziwe-ai.md, 7): liczebniki i odmiana („1 przedmiot”, „2 przedmioty”,
„5 przedmiotów”), skróty stopni, nazwy formatów plików i lematy innych osób w rozmowie („mojej siostry” →
„siostra”, rodzaj żeński — „Twoja siostra”). Dane osób: `dialog/osoby.yaml`.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

PEOPLE_PATH = Path(__file__).with_name("osoby.yaml")
LEVELS_SHORT = {"pierwszego stopnia": "I st.", "drugiego stopnia": "II st.", "jednolite magisterskie": "jednolite"}
LEVELS_WORDS = {"pierwszego stopnia": "I stopień", "drugiego stopnia": "II stopień",
                "jednolite magisterskie": "jednolite magisterskie"}
FORMATS = {"pdf": "PDF", "doc": "Word", "docx": "Word", "odt": "OpenDocument", "xls": "Excel", "xlsx": "Excel",
           "rtf": "RTF", "zip": "ZIP"}
_FILE = re.compile(r"\.(?:pdf|docx?|odt|xlsx?|rtf|zip)\b|_", re.IGNORECASE)


def oneline(text: str) -> str:
    """Tekst w jednym wierszu (białe znaki jako pojedyncze spacje) — do bloku kontekstu i historii."""
    return " ".join(text.split())


def plural(count: int, one: str, few: str, many: str) -> str:
    """Forma rzeczownika po liczebniku: 1 przedmiot, 2–4 przedmioty (bez 12–14), 5 przedmiotów."""
    if count == 1:
        return one
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return few
    return many


def courses_word(count: int) -> str:
    return plural(count, "przedmiot", "przedmioty", "przedmiotów")


def level_short(level: str | None) -> str:
    return LEVELS_SHORT.get(level or "", level or "")


def format_name(extension: str | None) -> str:
    return FORMATS.get((extension or "").lower().lstrip("."), (extension or "").upper())


def looks_like_file(title: str) -> bool:
    """Tytuł wygląda jak nazwa pliku (podkreślniki, rozszerzenie) — w tekście odpowiedzi zakazany (7.1)."""
    return bool(_FILE.search(title))


@lru_cache(maxsize=1)
def _people() -> list[dict]:
    return yaml.safe_load(PEOPLE_PATH.read_text(encoding="utf-8"))["osoby"]


def person_lemmas() -> set[str]:
    return {item["lemat"] for item in _people()}


def person(mention: str | None) -> tuple[str | None, str | None]:
    """(lemat, rodzaj) osoby z wzmianki („mojej siostry” → („siostra”, „f”)); nieznana — (None, None)."""
    from .linker import fold, letters

    if not mention:
        return None, None
    words = [fold(word) for word in letters(mention)]
    for item in _people():
        if any(word.startswith(start) for word in words for start in item["poczatki"]):
            return item["lemat"], item.get("rodzaj")
    return None, None


def genitive(lemma: str | None) -> str:
    """„współlokator” → „współlokatora” (napisy przycisków powrotu)."""
    return next((item["dopelniacz"] for item in _people() if item["lemat"] == lemma), lemma or "tej osoby")
