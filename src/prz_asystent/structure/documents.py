"""Struktura dokumentów korpusu: parsowanie pliku i wczytywanie zapisanych wyników z data/parsed."""

from __future__ import annotations

import json
import re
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
    return parsed, chunks(parsed)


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
