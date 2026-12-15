"""Tytuły formularzy do wyświetlania (reports/plan-prawdziwe-ai.md, 7.2).

Część wykazów na stronach wydziałów podaje tytuł wzięty z nazwy pliku („Podanie o indywidualna organizacje studiow
pdf”). Jednorazowo, poza produkcją, Bielik odtwarza polskie brzmienie takich tytułów; wynik po przeglądzie trafia do
`corpus/formularze-tytuly.yaml` i jest nakładany przy `studia buduj` (kolumna `formularze.tytul_wyswietlany`). Bez
wpisu tytuł zostaje, a gdy wygląda jak nazwa pliku — nazwa sprawy z `corpus/wydzialy.yaml` z rodzajem pisma.

Uruchom: `python -I -m prz_asystent.studia tytuly` (propozycje do przeglądu), potem `… tytuly --zastosuj` (magazyn bez
przebudowy).
"""

from __future__ import annotations

import re
import sqlite3
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

TITLES_PATH = Path("corpus/formularze-tytuly.yaml")
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
_ARTIFACT = re.compile(r"\b(?:pdf|docx?|odt|rtf|xlsx?)\b\.?$|_|^\W|\(\s*(?:pdf|docx?)\s*\)", re.IGNORECASE)
_KINDS = {"dziekanat": "Wniosek", "dyplom": "Dokument", "praktyki": "Dokument", "stypendia": "Załącznik"}
BATCH = 20


def _tokens(text: str) -> list[str]:
    return [word for word in _WORD.findall(text.lower()) if len(word) > 1]


def filename_like(title: str, filename: str) -> bool:
    """Tytuł wzięty z nazwy pliku: prawie wszystkie jego wyrazy są w nazwie pliku albo ma ślady pliku (podkreślniki,
    rozszerzenie na końcu, początek od znaku przestankowego)."""
    words = _tokens(title)
    if not words or _ARTIFACT.search(title):
        return True
    in_file = set(_tokens(filename))
    return sum(word in in_file for word in words) / len(words) >= 0.8


@lru_cache(maxsize=1)
def overrides(path: Path = TITLES_PATH) -> dict[str, str]:
    """Plik → tytuł po przeglądzie (corpus/formularze-tytuly.yaml)."""
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return {item["plik"]: item["tytul"] for item in data.get("tytuly") or [] if item.get("tytul")}


def display_title(title: str, filename: str, matter: str, kind: str, known: dict[str, str] | None = None) -> str:
    """Tytuł do wyświetlania: z przeglądu, oryginalny, a gdy wygląda jak plik — nazwa sprawy z rodzajem pisma."""
    from ..answering.faculty import matters

    known = overrides() if known is None else known
    if filename in known:
        return known[filename]
    if not _ARTIFACT.search(title) and not _looks_unpolish(title, filename):
        return title
    name = (matters().get(matter) or {}).get("nazwa", matter).split(" (", 1)[0]
    return f"{_KINDS.get(kind, 'Dokument')} — {name}"


def _looks_unpolish(title: str, filename: str) -> bool:
    """Z nazwy pliku i bez polskich znaków („Prosba o wczesniejsze odbycie praktyki”)."""
    return filename_like(title, filename) and not re.search(r"[ąćęłńóśźż]", title, re.IGNORECASE)


class Pozycja(BaseModel):
    nr: int
    tytul: str


class Tytuly(BaseModel):
    pozycje: list[Pozycja]


PROMPT = """Poprawiasz tytuły formularzy uczelni wzięte z nazw plików. Dla każdej pozycji podaj tytuł po polsku: \
z polskimi znakami, wielką literą tylko na początku i w nazwach własnych, bez nazwy formatu (pdf, doc), bez numerów \
wersji i dat z nazwy pliku. Nie dodawaj treści, której nie ma w tytule ani w nazwie pliku. Jeśli tytuł jest poprawny, \
przepisz go bez zmian."""


def candidates(db_path: Path) -> list[dict[str, Any]]:
    db = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
    try:
        rows = db.execute("SELECT DISTINCT wydzial, tytul, sprawa, kategoria, plik FROM formularze ORDER BY rowid")
        return [{"wydzial": faculty, "tytul": title, "sprawa": matter, "kategoria": kind, "plik": filename}
                for faculty, title, matter, kind, filename in rows if filename_like(title, filename)]
    finally:
        db.close()


def propose(llm: Any, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Propozycje Bielika partiami (temperatura 0) — do przeglądu przed zapisaniem."""
    proposals = []
    for start in range(0, len(rows), BATCH):
        batch = rows[start:start + BATCH]
        listing = "\n".join(f"{number}. tytuł: {row['tytul']} | plik: {row['plik']}"
                            for number, row in enumerate(batch, 1))
        found = llm.structured([{"role": "system", "content": PROMPT}, {"role": "user", "content": listing}], Tytuly,
                               max_tokens=1600)
        by_number = {item.nr: item.tytul.strip() for item in found.pozycje}
        for number, row in enumerate(batch, 1):
            proposals.append({"plik": row["plik"], "bylo": row["tytul"], "tytul": by_number.get(number) or row["tytul"]})
    return proposals


def write(proposals: list[dict[str, Any]], path: Path = TITLES_PATH) -> None:
    seen: dict[str, dict[str, Any]] = {}
    for item in proposals:
        seen.setdefault(item["plik"], item)
    header = ("# Tytuły formularzy do wyświetlania (reports/plan-prawdziwe-ai.md, 7.2): tytuły wzięte z nazw plików po\n"
              "# normalizacji Bielikiem i przeglądzie. `bylo` — tytuł z wykazu wydziału, `tytul` — do wyświetlania.\n"
              "# Nakładane przy `studia buduj` albo `studia tytuly --zastosuj` (kolumna formularze.tytul_wyswietlany).\n")
    body = yaml.safe_dump({"tytuly": list(seen.values())}, allow_unicode=True, sort_keys=False, width=120)
    path.write_text(header + body, encoding="utf-8")
    overrides.cache_clear()


def apply(db_path: Path) -> int:
    """Kolumna `tytul_wyswietlany` w istniejącym magazynie (bez przebudowy)."""
    db = sqlite3.connect(db_path)
    try:
        columns = {row[1] for row in db.execute("PRAGMA table_info(formularze)")}
        if "tytul_wyswietlany" not in columns:
            db.execute("ALTER TABLE formularze ADD COLUMN tytul_wyswietlany TEXT")
        rows = db.execute("SELECT rowid, tytul, plik, sprawa, kategoria FROM formularze").fetchall()
        known = overrides()
        db.executemany("UPDATE formularze SET tytul_wyswietlany = ? WHERE rowid = ?",
                       [(display_title(title, filename, matter, kind, known), rowid)
                        for rowid, title, filename, matter, kind in rows])
        db.commit()
        return len(rows)
    finally:
        db.close()
