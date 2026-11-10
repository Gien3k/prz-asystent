"""Tekst drogi prawnej (wyszukiwanie i odpowiedź modelu): rok kalendarzowy w zapytaniu weryfikatora, odmowa w tekście
modelu, odwołania [n] szkicu. Przeniesione z `assistant.py` bez zmiany znaczenia — potok odpowiedzi nie czyta tekstu
pytania sam (zasada Z1), a te funkcje dotyczą wyszukiwania i odpowiedzi modelu, nie przebiegu rozmowy.
"""

from __future__ import annotations

import re
from collections.abc import Callable

# Rok kalendarzowy w pytaniu („w 2026 roku”) wyznacza dzień stanu prawnego (analiza pytania), a weryfikator ocenia
# pytanie bez niego: przepisy rzadko podają rok, a sam rok zaniża ocenę (wynagrodzenie profesora: −1,37 z rokiem,
# 3,72 bez). Rok akademicki („2025/2026”) zostaje — podają go porozumienia na dany semestr.
_YEAR = re.compile(r"\s*\b(?:(?:w|na|za|od|do)\s+)?(?:roku\s+)?(?<![/\d])(?:19|20)\d{2}(?![/\d])\s*(?:r\.|r\b|roku\b)?",
                   re.IGNORECASE)
# Odmowa z zasady 3 polecenia („w dokumentach uczelni … nie ma odpowiedzi”) i jej warianty.
_REFUSAL = re.compile(r"nie ma (?:odpowiedzi|informacji|przepis)|nie zawieraj|nie określaj|nie rozstrzygaj|"
                      r"nie odpowiadaj|nie dotycz|brak (?:informacji|przepis|odpowiedzi)|nie (?:znaleziono|znalaz)"
                      r"|nie (?:można|da się) (?:określić|ustalić|podać|wskazać|stwierdzić)",
                      re.IGNORECASE)
_MARKERS = re.compile(r"\s*\[\d+(?:\s*,\s*\d+)*\]")  # odwołania [n] szkicu — numery z listy dla modelu, nie z kart
_REFERENCE = re.compile(r"\[(\d+)\]")


def without_year(text: str) -> str:
    return _YEAR.sub("", text)


def refusal(text: str) -> bool:
    return bool(_REFUSAL.search(text))


def without_markers(text: str) -> str:
    return _MARKERS.sub("", text)


def first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s+", text.strip(), maxsplit=1)[0] if text else ""


def named_references(text: str, name: Callable[[int], str | None]) -> str:
    """Odwołania [n] zastąpione nazwami przepisów (`name(n)`; None — bez zmiany)."""
    return _REFERENCE.sub(lambda match: name(int(match.group(1))) or match.group(0), text)
