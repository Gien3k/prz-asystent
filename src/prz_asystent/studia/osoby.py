"""Koordynatorzy i prowadzący z kart przedmiotów KRK: imię i nazwisko bez tytułów oraz dopasowanie nazwiska w odmianie
(„dr Strzałki”, „prof. Górnickiego”, „Kowalskiej” → Strzałka, Górnicki, Kowalska).

Karta podaje koordynatora („dr hab. inż. prof. PRz Dominik Strzałka”, kilku — po przecinku) i prowadzących
w wierszach z semestrem („semestr 2: mgr inż. Joanna Rysz , termin konsultacji …”). Tabela `prowadzacy` magazynu
studiów ma po wierszu na osobę: rola (koordynator albo prowadzący), osoba (z tytułem), imię, nazwisko i semestr.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

COORDINATOR = "koordynator"
TEACHER = "prowadzący"

# Tytuły i stopnie przed nazwiskiem (także „prof. PRz”, „dr n. med.”, „dr inż. arch.”).
_TITLE = re.compile(r"^(?:(?:prof|dr|hab|inż|inz|mgr|lic|arch|med|n|tech)\.?|PRz|PW|AGH|UR|UMCS|PAN)(?=\s|$)\s*")
_WORD = r"[^\W\d_]+(?:[-'’][^\W\d_]+)*"  # litery Unicode („Sočo”), nazwiska złożone („Sochacka-Piętal”)
# Dopiski po nazwisku i wpisy, które nie są osobami („Dziekanat WZ Administracyjne”, „…, . Dziekan administracyjne”).
_NOT_PERSON = {"dziekanat", "dzekanat", "dziekan", "administracyjne", "administracyjnie", "katedra", "zakład",
               "pracownicy", "brak", "koordynatora"}


@dataclass(frozen=True)
class Person:
    full: str  # z tytułami, jak na karcie
    first: str
    last: str
    semester: int | None = None
    role: str = COORDINATOR

    @property
    def name(self) -> str:
        return f"{self.first} {self.last}".strip()


def _plain(text: str) -> str:
    """Imię i nazwisko bez tytułów na początku („dr hab. inż. prof. PRz Jan Kowalski” → „Jan Kowalski”)."""
    text = text.strip(" ,;.")
    while True:
        stripped = _TITLE.sub("", text)
        if stripped == text:
            return text.strip()
        text = stripped


def person(text: str, role: str = COORDINATOR, semester: int | None = None) -> Person | None:
    """Osoba z tekstu karty; None — brak nazwiska („brak koordynatora”, „.”)."""
    full = re.sub(r"\s+", " ", text).strip(" ,;.")
    words = []
    for word in re.findall(_WORD, _plain(full)):
        if word.lower() in _NOT_PERSON:
            break
        if word[0].isupper():
            words.append(word)
    if len(words) < 2:
        return None
    # Imię to pierwszy wyraz, nazwisko — ostatni („Dov Bronisław Wajnryb” → Dov, Wajnryb).
    full = re.split(r"\s*,\s*\.?\s*(?:dziekan\w*|administrac\w*)", full, flags=re.IGNORECASE)[0].strip(" ,;.")
    return Person(full, words[0], words[-1], semester, role)


def coordinators(text: str | None) -> list[Person]:
    """Koordynatorzy z pola karty (kilku — po przecinku albo średniku)."""
    found = []
    for part in re.split(r"\s*[,;]\s*(?=(?:prof|dr|mgr|inż|[A-ZĄĆĘŁŃÓŚŹŻ]))", text or ""):
        found += [item for item in [person(part)] if item]
    return found


def teachers(lines: list[str]) -> list[Person]:
    """Prowadzący z wierszy karty „semestr 2: mgr inż. Joanna Rysz , termin konsultacji …” (kilka osób po przecinku)."""
    found = []
    for line in lines:
        match = re.match(r"\s*semestr\s+(\d+)\s*:\s*(.*)", line, re.IGNORECASE)
        semester, rest = (int(match.group(1)), match.group(2)) if match else (None, line)
        rest = re.split(r"\s*,?\s*(?:termin\w*\s+konsultacj|konsultacj|\()", rest, maxsplit=1, flags=re.IGNORECASE)[0]
        for part in re.split(r"\s*[,;]\s*(?=(?:prof|dr|mgr|inż|[A-ZĄĆĘŁŃÓŚŹŻ]))", rest):
            found += [item for item in [person(part, TEACHER, semester)] if item]
    return found


def fold(word: str) -> str:
    """Małe litery bez polskich znaków (porównanie odporne na pisownię bez ogonków)."""
    return "".join(char for char in unicodedata.normalize("NFD", word.lower().replace("ł", "l"))
                   if unicodedata.category(char) != "Mn")


# Końcówki odmiany nazwisk: przymiotnikowe (-ski, -cki, -dzki i żeńskie), rzeczownikowe (-a, -y, -owi, -em, -ą…).
_ENDINGS = ("skiego", "ckiego", "dzkiego", "skiemu", "ckiemu", "skiej", "ckiej", "dzkiej", "skim", "ckim", "ską",
            "cką", "ska", "cka", "dzka", "ski", "cki", "dzki", "owie", "owi", "iem", "ego", "emu", "em", "ej",
            "ą", "ę", "a", "y", "i", "u", "e", "o")


def stem(word: str) -> str:
    """Rdzeń nazwiska bez końcówki odmiany („Strzałki” → „strzałk”, „Kowalskiej” → „kowal”, „Nowaka” → „nowak”)."""
    lower = word.lower()
    for ending in _ENDINGS:
        if lower.endswith(ending) and len(lower) - len(ending) >= 3:
            return lower[: -len(ending)]
    return lower


def _feminine(word: str) -> bool | None:
    """Rodzaj nazwiska przymiotnikowego z odmiany (-ska, -skiej, -ską → żeńskie; -ski, -skiego… → męskie)."""
    lower = word.lower()
    if re.search(r"(?:sk|ck|dzk)(?:a|iej|ą)$", lower):
        return True
    if re.search(r"(?:sk|ck|dzk)(?:i|iego|iemu|im)$", lower):
        return False
    return None


def same_surname(asked: str, surname: str) -> bool:
    """Wyraz z pytania to nazwisko w odmianie: ten sam rdzeń (co najmniej 3 litery), a przy nazwiskach
    przymiotnikowych ten sam rodzaj („Kowalskiej” to nie „Kowalski”). Nazwiska złożone — każda część osobno."""
    parts = [part for part in re.split(r"[-\s]+", surname) if part]
    for part in parts or [surname]:
        if fold(asked) == fold(part):
            return True
        own, other = stem(asked), stem(part)
        if len(own) >= 3 and fold(own) == fold(other):
            mine, theirs = _feminine(asked), _feminine(part)
            # Odmiana nazwiska przymiotnikowego („Kowalskiej”) pasuje tylko do przymiotnikowego tego samego rodzaju
            # (nie do „Kowal” ani „Kowalski”).
            if mine is None or (theirs is not None and mine == theirs):
                return True
    return False
