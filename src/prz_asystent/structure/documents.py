"""Struktura dokumentów korpusu: parsowanie pliku i wczytywanie zapisanych wyników z data/parsed."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from pathlib import Path

from ..corpus import pdftext
from ..corpus.inventory import Document
from . import lines
from .parser import Chunk, ParsedText, chunks, parse

PARSED_DIR = Path("data/parsed")


def parse_document(document: Document) -> tuple[ParsedText, list[Chunk]]:
    pages = pdftext.extract_pages(Path(document.path))
    prepared = lines.prepare(pages, footnotes=document.source == "eli")
    parsed = parse(prepared, future_notes(document, pages))
    found = chunks(parsed)
    wanted = _selected_units().get(document.work)
    return parsed, select_units(found, wanted) if wanted else found


SOURCES_PATH = Path("corpus/sources.yaml")
_SELECTED: dict[str, list[str]] | None = None


def _selected_units() -> dict[str, list[str]]:
    """Dzieła-wyciągi (`units` w corpus/sources.yaml): tylko wybrane przepisy, np. z ustawy o świadczeniach opieki
    zdrowotnej te o ubezpieczeniu studentów i doktorantów."""
    global _SELECTED
    if _SELECTED is None:
        import yaml

        works = yaml.safe_load(SOURCES_PATH.read_text(encoding="utf-8")).get("works", {})
        _SELECTED = {work: spec["units"] for work, spec in works.items() if spec.get("units")}
    return _SELECTED


_POINT_ID = re.compile(r"pkt(\d+[a-z]*)")


def select_units(found: list[Chunk], wanted: list[str]) -> list[Chunk]:
    """Wybrane przepisy wyciągu: jednostka „art67/ust5” z całą treścią (także jej części, np. „art67/ust5/…”),
    a punkt jednostki „art66/ust1/pkt20” — jako osobny przepis ze wstępem ustępu („Obowiązkowi ubezpieczenia
    zdrowotnego podlegają:”) i treścią samego punktu, bez pozostałych kilkudziesięciu punktów."""
    selected: list[Chunk] = []
    for chunk in found:
        if any(chunk.id == unit or chunk.id.startswith(unit + "/") for unit in wanted):
            selected.append(chunk)
            continue
        for unit in wanted:
            point = _POINT_ID.fullmatch(unit[len(chunk.id) + 1:]) if unit.startswith(chunk.id + "/") else None
            text = point_text(chunk.text, point.group(1)) if point else None
            if text:
                selected.append(replace(chunk, id=unit, unit=f"{chunk.unit} pkt {point.group(1)}", text=text))
    return selected


def point_text(text: str, number: str) -> str | None:
    """Wstęp jednostki (do pierwszego punktu) i treść punktu `number` (do następnego punktu); None bez punktu."""
    first = re.search(r"(?m)^\s*1\)\s", text)
    body = re.search(rf"(?ms)^\s*{re.escape(number)}\)\s.*?(?=^\s*\d+[a-z]*\)\s|\Z)", text)
    if first is None or body is None:
        return None
    return f"{text[: first.start()].rstrip()}\n{body.group(0).strip()}"


def future_notes(document: Document, pages: list[str]) -> frozenset[str]:
    """Przypisy tekstu jednolitego z Dziennika Ustaw o dodaniu przepisu, które wejdzie w życie po dniu tekstu
    („Dodany przez art. 145 pkt 1 ustawy … o zawodzie psychologa …; wejdzie w życie z dniem 19 lutego 2027 r.”
    w tekście z 17.09.2026). Zmienione brzmienia („W brzmieniu ustalonym …”) tekst podaje obok obecnych pod tym samym
    numerem, a dodane zdanie („Zdanie drugie dodane …”) nie czyni przyszłym całego punktu."""
    if document.source != "eli" or document.role != "tekst_jednolity" or document.act_date is None:
        return frozenset()
    from ..versions.changes import footnote_date

    notes = lines.footnotes(pages)
    return frozenset(number for number, text in notes.items() if re.match(r"Dodan[aey]?\b", text)
                     and (day := footnote_date(text, notes)) and day > document.act_date)


def unit_id(query: str) -> str:
    """Zapis przepisu z polecenia na id jednostki: „zal13 § 54 ust. 3” → „zal13/§54/ust3”, „art. 75” → „art75”."""
    text = re.sub(r"(?i)\bart\.\s*", "art", query.strip())
    text = re.sub(r"§\s*", "§", text)
    text = re.sub(r"(?i)\bust\.\s*", "ust", text)
    return "/".join(text.split())


def load_chunks(document: Document) -> list[Chunk]:
    """Fragmenty dokumentu: z data/parsed, a gdy ich tam nie ma (np. akty zmieniające) — świeżo sparsowane."""
    saved = PARSED_DIR / f"{document.id}.json"
    if saved.exists():
        return [Chunk(**row) for row in json.loads(saved.read_text(encoding="utf-8"))["chunks"]]
    return parse_document(document)[1]
