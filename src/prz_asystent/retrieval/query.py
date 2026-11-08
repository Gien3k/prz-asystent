"""Analiza pytania przed wyszukiwaniem: określenia potoczne ze słownika i przepisy wskazane wprost (§, art.)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

GLOSSARY_PATH = Path("corpus/slownik.yaml")
# Końcówki fleksyjne dopuszczane po temacie wyrazu ze słownika: „dziekankę”, „akademiku”, „zaocznych”.
_ENDINGS = {
    "", "a", "u", "e", "y", "i", "ę", "ą", "ie", "em", "om", "ów", "ach", "ami", "owi", "iem",
    "ego", "ej", "emu", "ym", "ymi", "ych", "iego", "iej", "im", "imi", "ich", "m", "mi", "ch",
}
_VOWELS = "aeiouyąę"
_WORD = re.compile(r"\w+")
_NUMBER = r"(\d+[a-z]?)"
_UNIT = re.compile(
    rf"(?:(§|\bparagraf\w*)|(\bart\.|\bartyku[łl]\w*))\s*{_NUMBER}"
    rf"(?:\s*(?:\bust\.?|\bustęp\w*)\s*{_NUMBER})?",
    re.IGNORECASE,
)
_ATTACHMENT = re.compile(rf"\bzałącznik\w*\s+(?:nr\s*)?{_NUMBER}", re.IGNORECASE)
_WORKS = (
    (re.compile(r"\bregulamin\w*\s+studiów", re.IGNORECASE), "regulamin-studiow"),
    (re.compile(r"\bregulamin\w*\s+(?:świadczeń|stypendi)", re.IGNORECASE), "regulamin-swiadczen"),
    (re.compile(r"\bstatut\w*", re.IGNORECASE), "statut"),
    (re.compile(r"\brozporządzen\w*", re.IGNORECASE), "rozporzadzenie-studia"),
    (re.compile(r"\bustaw\w*", re.IGNORECASE), "ustawa-pswin"),
)


@dataclass(frozen=True)
class UnitReference:
    """Przepis wskazany w pytaniu, np. „§ 54 ust. 3 regulaminu studiów” → („regulamin-studiow”, „§54/ust3”)."""

    work: str | None  # None: dokument nie wynika z pytania
    unit: str


class Glossary:
    """Słownik określeń potocznych (corpus/slownik.yaml): „dziekanka” → „urlop od zajęć”."""

    def __init__(self, entries: dict[str, list[str]]) -> None:
        self.entries = [(term, [word.lower() for word in _WORD.findall(term)], expansions)
                        for term, expansions in entries.items()]

    @classmethod
    def load(cls, path: Path = GLOSSARY_PATH) -> Glossary:
        return cls(yaml.safe_load(path.read_text(encoding="utf-8")) or {})

    def expand(self, question: str) -> list[str]:
        """Terminy z aktów prawnych odpowiadające określeniom potocznym z pytania (bez powtórzeń)."""
        words = [word.lower() for word in _WORD.findall(question)]
        found: list[str] = []
        for term, parts, expansions in self.entries:
            if term.isupper():
                # Skróty („DS”, „IOS”) tylko wielkimi literami, żeby nie łapać zwykłych wyrazów.
                matched = re.search(rf"\b{re.escape(term)}\b", question) is not None
            else:
                matched = any(all(_inflected(words[start + i], part) for i, part in enumerate(parts))
                              for start in range(len(words) - len(parts) + 1))
            if matched:
                found += [expansion for expansion in expansions if expansion not in found]
        return found


def _inflected(word: str, term: str) -> bool:
    """Czy `word` to odmiana wyrazu `term`: temat (bez końcowej samogłoski) i typowa końcówka."""
    stem = term[:-1] if len(term) > 4 and term[-1] in _VOWELS else term
    return word.startswith(stem) and word[len(stem):] in _ENDINGS


def unit_references(question: str) -> list[UnitReference]:
    """Przepisy wskazane w pytaniu numerem. Bez nazwy dokumentu „art.” oznacza ustawę, a „§” — dowolny dokument."""
    named = [work for pattern, work in _WORKS if pattern.search(question)]
    attachment = _ATTACHMENT.search(question)
    prefix = f"zal{attachment.group(1)}/" if attachment else ""
    found = []
    for match in _UNIT.finditer(question):
        paragraph, article, number, ust = match.groups()
        if article:
            unit, work = f"art{number}", "ustawa-pswin"
        else:
            unit, work = f"{prefix}§{number}", named[0] if len(named) == 1 else None
        if ust:
            unit += f"/ust{ust}"
        found.append(UnitReference(work, unit))
    return found
