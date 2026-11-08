"""Kierunek studiów z pytania a wiersze cytowanej tabeli opłat.

Na „Ile kosztuje semestr zaocznej architektury 2 stopień?” Bielik podał 3100 zł z wiersza „Budownictwo”, bo nagłówek
grupy to „Wydział Budownictwa, Inżynierii Środowiska i Architektury”, a kierunku „Architektura” w tabeli studiów
niestacjonarnych nie ma. Kierunek z pytania szukamy w nazwach wierszy (bez słów z nagłówków wydziałów); słowo
z pytania, które pasuje tylko do nagłówka wydziału, to kierunek spoza tabeli. Kreska w kolumnie poziomu studiów
(„studia II stopnia”) oznacza, że kierunek na tym poziomie nie jest prowadzony.
"""

from __future__ import annotations

import re
from typing import Any

from ..api.layout import layout

_FOLD = str.maketrans("ąćęłńóśźż", "acelnoszz")
_WORD = re.compile(r"[^\W\d_]{4,}")
_DASH = {"-", "–", "—"}
# Słowa nagłówka wydziału, które nie nazywają dziedziny: „Wydział Mechaniczno-Technologiczny w Stalowej Woli” —
# „Stalowej Woli” to miejsce (od przyimka „w” do końca nazwy).
_PLACE = re.compile(r"\s(?:w|we)\s.*$")
_SECOND = re.compile(r"\b(?:II|2|drugi\w*)\s*(?:st\.?|stop\w*)|magistersk\w*|\bmgr\b", re.IGNORECASE)
_FIRST = re.compile(r"\b(?:I|1|pierwsz\w*)\s*(?:st\.?|stop\w*)|inżyniersk\w*|licencjack\w*", re.IGNORECASE)


def _fold(word: str) -> str:
    return word.lower().translate(_FOLD)


def same_word(first: str, second: str) -> bool:
    """Ten sam wyraz mimo odmiany i literówki: wspólny początek co najmniej 5 liter i najwyżej 3 litery różnicy na
    końcu krótszego („architektóry” i „Architektury”, „informatyki” i „Informatyka”)."""
    a, b = _fold(first), _fold(second)
    common = 0
    while common < min(len(a), len(b)) and a[common] == b[common]:
        common += 1
    return common >= max(5, min(len(a), len(b)) - 3)


def fee_tables(text: str) -> list[dict[str, Any]]:
    """Tabele z wierszami kierunków (co najmniej trzy wiersze z wartościami i nagłówek grupy „Wydział …”)."""
    return [block for block in layout(text) if block["typ"] == "tabela"
            and sum("komorki" in row for row in block["wiersze"]) >= 3
            and any(str(row.get("grupa", "")).startswith("Wydział") for row in block["wiersze"])]


def asked_level(question: str) -> str | None:
    if _SECOND.search(question):
        return "II"
    if _FIRST.search(question):
        return "I"
    return None


def level_column(columns: list[str] | None, level: str) -> int | None:
    """Numer kolumny poziomu studiów („studia II stopnia”) w nazwach kolumn tabeli."""
    for place, name in enumerate(columns or []):
        if re.search(rf"(?<![IV]){level}\s+stop", name):
            return place
    return None


def missing_course(question: str, table: dict[str, Any]) -> tuple[str, str] | None:
    """Słowo z pytania, które pasuje do nazwy wydziału, a do żadnego wiersza tabeli: (słowo, nagłówek wydziału).
    Pytanie, które samo nazywa wydział („na Wydziale Budowy Maszyn i Lotnictwa”), pomijamy."""
    if re.search(r"wydzia", question, re.IGNORECASE):
        return None
    rows = [row["komorki"][0] for row in table["wiersze"] if "komorki" in row]
    row_words = [word for name in rows for word in _WORD.findall(name)]
    for header in (row["grupa"] for row in table["wiersze"] if "grupa" in row):
        field = _PLACE.sub("", header.removeprefix("Wydział"))
        for asked in _WORD.findall(question):
            if len(asked) >= 6 and any(same_word(asked, word) for word in _WORD.findall(field)) \
                    and not any(same_word(asked, word) for word in row_words):
                return asked, header
    return None


def matching_rows(question: str, table: dict[str, Any]) -> list[dict[str, Any]]:
    """Wiersze tabeli, których nazwa w całości (wyrazy od 4 liter) pasuje do słów pytania."""
    asked = _WORD.findall(question)
    found = []
    for row in table["wiersze"]:
        if "komorki" not in row:
            continue
        words = _WORD.findall(row["komorki"][0])
        if words and all(any(same_word(word, other) for other in asked) for word in words):
            found.append(row)
    return found


def course_problems(question: str, answer: str, cited: list[Any]) -> list[str]:
    """Prośby o poprawkę, gdy odpowiedź podaje kwotę z tabeli opłat, a kierunku z pytania nie ma w jej wierszach albo
    na pytanym poziomie studiów ma kreskę. `cited`: cytowane przepisy (`Source`)."""
    amounts = {value.replace(" ", "") for value in re.findall(r"\d[\d  ]*\d", answer)}
    problems = []
    for source in cited:
        for table in fee_tables(source.hit.entry.text):
            values = {cell for row in table["wiersze"] for cell in row.get("komorki", [])[1:]}
            if not amounts & values:
                continue  # odpowiedź nie podaje kwoty z tej tabeli
            if missing := missing_course(question, table):
                word, header = missing
                problems.append(
                    f"kierunku z pytania („{word}”) nie ma w wierszach cytowanej tabeli opłat [{source.number}] — to "
                    f"słowo jest tylko w nazwie wydziału („{header}”), więc kwota w odpowiedzi dotyczy innego "
                    "kierunku: napisz wprost, że w tej tabeli opłat (ta forma studiów i ten cykl kształcenia) "
                    "kierunek nie jest wymieniony, i nie podawaj kwoty z innego wiersza")
                continue
            level = asked_level(question)
            column = level_column(table.get("kolumny"), level) if level else None
            rows = matching_rows(question, table)
            if column is not None and rows and all(row["komorki"][column] in _DASH for row in rows):
                name, header = rows[0]["komorki"][0], table["kolumny"][column]
                problems.append(
                    f"kierunek „{name}” ma w cytowanej tabeli opłat [{source.number}] w kolumnie „{header}” kreskę — "
                    "na tym poziomie w tej formie studiów nie jest prowadzony: napisz to wprost i nie podawaj kwoty "
                    "z innego wiersza ani kolumny")
    return problems
