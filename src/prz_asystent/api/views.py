"""Dane dla aplikacji: odpowiedź z podstawą prawną, brzmienia przepisu na dzień, historia przepisu i oś czasu."""

from __future__ import annotations

import html
import json
import re
import sqlite3
from datetime import date
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote

from ..answering.assistant import Response
from ..answering.prompt import Source, card_titles, people_heading, validity
from ..answering.question import polish_date
from ..corpus.sync import HISTORY_START
from ..retrieval.catalog import Catalog, Entry, parent_of
from ..retrieval.search import Hit
from ..versions.store import similarity
from .layout import layout

_MARKER = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
SAME_PROVISION = 0.5  # poniżej tego podobieństwa pod tym samym numerem stał inny przepis
BIP = "https://bip.prz.edu.pl"
ISAP = "https://isap.sejm.gov.pl/isap.nsf/DocDetails.xsp?id=W{journal}{year}{position:07d}"
# Dokumenty, których nowe teksty zaznaczamy na osi czasu (ustawa zmienia się zbyt często, by pokazać każdy tekst).
TIMELINE_WORKS = ("regulamin-studiow", "statut", "regulamin-swiadczen", "zasady-oplat", "regulamin-szkoly-doktorskiej")


class Library:
    """Pliki dokumentów i ich strony źródłowe: link do lokalnej kopii PDF (z numerem strony) i do BIP albo ISAP;
    krótkie nazwy dzieł do wyświetlania („Regulamin studiów” zamiast pełnego tytułu)."""

    def __init__(self, db_path: Path, short: dict[str, str]) -> None:
        db = sqlite3.connect(db_path)
        rows = db.execute("SELECT id, path, origin FROM documents").fetchall()
        db.close()
        self.paths = {document: Path(path) for document, path, _ in rows if path}
        self.origins = {document: origin for document, _, origin in rows}
        self.short = short

    def pdf(self, document: str) -> Path | None:
        path = self.paths.get(document)
        return path if path is not None and path.suffix.lower() == ".pdf" and path.exists() else None

    def pdf_url(self, document: str, page: int | None) -> str | None:
        if self.pdf(document) is None:
            return None
        return f"/dokumenty/{quote(document)}" + (f"#page={page}" if page else "")

    def source_url(self, document: str) -> str | None:
        origin = self.origins.get(document) or ""
        if found := re.fullmatch(r"(DU|MP)/(\d{4})/(\d+)", origin):
            return ISAP.format(journal=found.group(1), year=found.group(2), position=int(found.group(3)))
        if origin.startswith("http"):
            return origin  # strona uczelni spoza BIP (np. porozumienia na stronach dla studentów)
        return BIP + origin if origin.startswith("/") else None


def response_json(response: Response, library: Library) -> dict[str, Any]:
    """Odpowiedź dla aplikacji. Podstawa prawna jest numerowana od 1 (model widział dłuższą listę przepisów),
    a odwołania [n] w tekście są przenumerowane tak samo."""
    shown = {citation.source.number: place for place, citation in enumerate(response.citations, start=1)}
    text = _MARKER.sub(lambda match: "[" + ", ".join(str(shown.get(int(number), number))
                                                     for number in re.split(r"\s*,\s*", match.group(1))) + "]",
                       polish_quotes(response.text))
    asked = response.asked or response.question
    return {
        "rodzaj": response.kind,
        "tekst": text,
        "pytanie": response.question,
        "pytanie_rozumiane": asked,
        "dzien": response.day.isoformat(),
        "dzien_slownie": polish_date(response.day),
        "rocznik": response.cohort,
        "przyjeto": response.notes,
        "ostrzezenia": response.warnings,
        "podstawa": [source_json(citation.source, library, citation.quote, shown[citation.source.number],
                                 answer=f"{asked}\n{text}")
                     for citation in response.citations],
        "czas": response.seconds,
    }


_STRAIGHT_QUOTES = (re.compile(r"(?<![\w„])'([^'\n]{1,80}?)'(?!\w)"), re.compile(r'(?<![\w„])"([^"\n]{1,120}?)"(?!\w)'))


def polish_quotes(text: str) -> str:
    """Proste cudzysłowy z modelu ('bardzo dobry', "zaliczenie") zamienione na polskie („bardzo dobry”)."""
    for pattern in _STRAIGHT_QUOTES:
        text = pattern.sub("„\\1”", text)
    return text


def source_json(source: Source, library: Library, quote_text: str | None = None,
                number: int | None = None, answer: str | None = None) -> dict[str, Any]:
    entry = source.hit.entry
    item = entry_json(entry, library, source.hit.upcoming, quote_text)
    if answer:
        answer_rows(item["bloki"], answer)
    return {
        "numer": number or source.number,
        "naglowek": people_heading(entry, item["dokument"]),
        **item,
        "cytat": quote_text,
        "zaznaczenie": highlight(item["tekst"], quote_text) if quote_text else None,
    }


def entry_json(entry: Entry, library: Library, upcoming: bool = False, quote_text: str | None = None) -> dict[str, Any]:
    since, until = (entry.since, entry.until) if entry.since else (entry.valid_from, entry.valid_to)
    short = library.short.get(entry.work, entry.work)
    title, subtitle = card_titles(entry, short)
    fragment = bool(_FRAGMENT.search(entry.unit))
    marked = highlights(entry.text, quote_text) if quote_text else None
    return {
        "dzielo": entry.work,
        "dokument": short,
        "tytul": title,  # karta i panel: wiersz wyróżniony …
        "podtytul": subtitle,  # … i wiersz pod nim
        "jednostka": entry.unit,
        "oznaczenie": entry.display,
        "tekst": reflow(entry.text) if fragment else entry.text,
        # Panel: akapity i tabele (wiersze tabel opłat, stawek, Erasmusa) z zaznaczonym cytatem.
        "bloki": layout(entry.text, marked, reflow if fragment else None, highlight),
        "obowiazywanie": validity(Hit(entry, 0.0, "", upcoming=upcoming)),
        "od": since.isoformat() if since else None,
        "do": until.isoformat() if until else None,
        "przyszly": upcoming,
        "tytul_dokumentu": entry.document_title,
        "pdf": library.pdf_url(entry.document, entry.page),
        "zrodlo": library.source_url(entry.document),
    }


_FRAGMENT = re.compile(r"(?:^|/)fragment\d+$")  # część dokumentu bez paragrafów: tekst prosto z PDF
_ITEM = re.compile(r"(?:\d+[a-z]?[.)]|[a-z]\)|[IVX]+\.|§\s*\d|[-–—•▪●*\uf0a7\uf0b7\uf0d8])(?:\s|$)")
_ABBREVIATION = re.compile(r"\b(?:r|nr|ust|pkt|art|lit|poz|im|zm|późn|tj|np|ok|ds|ul|pok|godz|tel|dr|hab|inż|mgr|"
                           r"prof)\.$", re.IGNORECASE)


def reflow(text: str) -> str:
    """Tekst z PDF bez struktury (porozumienia, komunikaty, procedury) jest łamany jak w pliku. Łączymy wiersze
    przerwane w środku zdania; zostaje podział przed punktami wyliczeń, po dwukropku, średniku i końcu zdania
    oraz w wierszach tabel (wiersz kończący się liczbą)."""
    lines: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if lines and _continues(lines[-1], line):
            lines[-1] = f"{lines[-1]} {line}"
        else:
            lines.append(line)
    return "\n".join(lines)


def _continues(previous: str, line: str) -> bool:
    if _ITEM.match(line) or previous.endswith((":", ";")) or " | " in previous or " | " in line:
        return False  # „ | ”: wiersz tabeli ze strony WWW
    if previous.endswith((".", "!", "?")) and not _ABBREVIATION.search(previous):
        return False
    if line[0].islower():
        return True
    if _AMOUNT_END.search(previous):
        return False  # „… wynosi 1400 zł” / „Przewodniczący Samorządu …”, „Informatyka 3450 zł” / „Mechanika …”
    return previous[-1].islower() or previous[-1] in ",(–-"


_AMOUNT_END = re.compile(r"\d\s*(?:zł|złotych|euro|€|%)$")


def highlight(text: str, fragment: str) -> list[int] | None:
    """Położenie cytatu w treści przepisu [od, do) — bez względu na odstępy i wielkość liter, do granic wyrazów
    (model ucina długi cytat w pół słowa)."""
    words = re.findall(r"\w+", fragment)
    if not words:
        return None
    found = re.search(r"\W+".join(map(re.escape, words)), text, re.IGNORECASE)
    if not found:
        return None
    start, end = found.span()
    while start > 0 and text[start - 1].isalnum():
        start -= 1
    while end < len(text) and text[end].isalnum():
        end += 1
    return [start, end]


def highlights(text: str, fragment: str, minimum: int = 3) -> list[list[int]]:
    """Położenia cytatu w treści. Cytat bywa sklejony z kilku miejsc przepisu (tytuł tabeli i jeden jej wiersz),
    więc gdy nie ma go w całości, zaznaczamy kolejne najdłuższe ciągi jego wyrazów (co najmniej `minimum`)."""
    if whole := highlight(text, fragment):
        return [whole]
    words = re.findall(r"\w+", fragment)
    found: list[list[int]] = []
    position, start = 0, 0
    while start + minimum <= len(words):
        for end in range(len(words), start + minimum - 1, -1):
            match = re.compile(r"\W+".join(map(re.escape, words[start:end])), re.IGNORECASE).search(text, position)
            if match:
                found.append(_whole_words(text, *match.span()))
                position, start = match.end(), end
                break
        else:
            start += 1
    return found


_AMOUNT = re.compile(r"(\d[\d  ]*(?:[.,]\d+)?)\s*(?:zł|złotych|złote|€|euro|EUR|%)", re.IGNORECASE)
_COHORT = re.compile(r"\d{4}/\d{4}")


def answer_rows(blocks: list[dict[str, Any]], answer: str) -> list[dict[str, Any]]:
    """Zaznaczenie w tabeli z kwoty podanej w odpowiedzi: wiersz z tą kwotą (przy kilku — ten, którego nazwa pasuje
    do pytania i odpowiedzi, np. „Informatyka” do „informatyki”) i nagłówek jego grupy („Wydział …”).

    Cytat od modelu bywa tytułem tabeli z ucięciem w pół wiersza; wyszukany w tekście zaznaczał wtedy inny wydział
    niż ten z odpowiedzią, a wiersz z kwotą wcale. Gdy kwota z odpowiedzi jest w tabeli, zaznaczenia wynikają z niej,
    a zaznaczenia akapitów (tytuł tabeli) znikają. `answer`: pytanie i odpowiedź (kwoty tylko z jednostką)."""
    amounts = {_number(match.group(1)) for match in _AMOUNT.finditer(_COHORT.sub(" ", answer))}
    if not amounts:
        return blocks
    words = _label_stems(answer)
    chosen = False
    for block in blocks:
        if block["typ"] != "tabela":
            continue
        rows = block["wiersze"]
        candidates = [place for place, row in enumerate(rows)
                      if "komorki" in row and any(_number(cell) in amounts for cell in row["komorki"][1:])]
        scores = {place: len(_label_stems(rows[place]["komorki"][0]) & words) for place in candidates}
        best = max(scores.values(), default=0)
        picked = [place for place in candidates if scores[place] == best] if best else \
            (candidates if len(candidates) == 1 else [])
        if not picked:
            continue
        chosen = True
        marked = set(picked)
        for place in picked:
            group = next((before for before in range(place - 1, -1, -1) if "grupa" in rows[before]), None)
            if group is not None:
                marked.add(group)
        for place, row in enumerate(rows):
            row["zaznaczony"] = place in marked
    if chosen:
        for block in blocks:
            if block["typ"] == "tekst":
                block["zaznaczenia"] = []
    return blocks


def _number(text: str) -> float | None:
    found = re.search(r"\d+(?:[.,]\d+)?", re.sub(r"[  ]", "", text))
    return float(found.group().replace(",", ".")) if found else None


def _label_stems(text: str) -> set[str]:
    return {word[:5].casefold() for word in re.findall(r"[^\W\d_]{4,}", text)}


def _whole_words(text: str, start: int, end: int) -> list[int]:
    while start > 0 and text[start - 1].isalnum():
        start -= 1
    while end < len(text) and text[end].isalnum():
        end += 1
    return [start, end]


def provision_at(catalog: Catalog, library: Library, work: str, unit: str, day: date) -> list[dict[str, Any]]:
    """Brzmienie przepisu (i jego części) obowiązujące w dniu `day`."""
    mask = catalog.in_force(day)
    upcoming = catalog.upcoming(day)
    return [entry_json(catalog.entries[index], library, bool(upcoming[index]))
            for index in catalog.by_parent.get((work, parent_of(unit)), [])
            if (mask[index] or upcoming[index]) and _within(catalog.entries[index].unit, unit)]


def provision_history(catalog: Catalog, library: Library, work: str, unit: str) -> list[dict[str, Any]]:
    """Kolejne brzmienia przepisu, od najstarszego (z brzmieniem „po zmianie” z tekstu ujednoliconego). Teksty
    dokumentu powtarzające to samo brzmienie dają jedną pozycję. Gdy pod tym numerem stał wcześniej inny przepis
    (zmiana numeracji), pozycja dostaje odpowiednik z ówczesnego tekstu (jak `prz_asystent.versions historia`)."""
    indexes = catalog.by_unit.get((work, unit.replace("@po_zmianie", "")), [])
    versions = sorted((catalog.entries[index] for index in indexes), key=lambda e: (e.valid_from or date.min, e.provision))
    shown: list[tuple[Entry, dict[str, Any]]] = []
    for entry in versions:
        item = entry_json(entry, library, entry.status == "po_zmianie")
        if not any((other["tekst"], other["od"]) == (item["tekst"], item["od"]) for _, other in shown):
            shown.append((entry, item))
    following: Entry | None = None  # brzmienie następne w czasie (albo jego odpowiednik)
    for entry, item in reversed(shown):
        if (following is not None and following.document != entry.document
                and similarity(entry.text, following.text) < SAME_PROVISION):
            match = _counterpart(catalog, entry.document, following.text)
            if match is not None:
                item["odpowiednik"] = {"oznaczenie": match.display, "tekst": match.text}
                following = match
                continue
        following = entry
    return [item for _, item in shown]


def _counterpart(catalog: Catalog, document: str, text: str) -> Entry | None:
    """Przepis dokumentu najbardziej podobny do `text`, o ile dość podobny: odpowiednik po zmianie numeracji."""
    best, best_ratio = None, SAME_PROVISION
    matcher = SequenceMatcher(None, autojunk=False)
    matcher.set_seq2(text)  # dane o `text` liczone raz dla całego dokumentu
    words = _words(text)
    if len(words) < 5:
        return None  # „5a. (uchylony)” pasuje do każdego uchylonego przepisu
    for index in catalog.by_document.get(document, []):
        other = catalog.entries[index]
        if other.kind != "przepis":
            continue
        # Wstępny odsiew po wspólnych wyrazach: porównanie znak po znaku z każdym przepisem ustawy trwało sekundy.
        shared = _words(other.text)
        if len(words & shared) < 0.3 * len(words | shared):
            continue
        matcher.set_seq1(other.text)
        if matcher.real_quick_ratio() >= best_ratio and (ratio := matcher.ratio()) >= best_ratio:
            best, best_ratio = other, ratio
    return best


@lru_cache(maxsize=50_000)
def _words(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"\w+", text.lower()))


def timeline(db_path: Path, titles: dict[str, str]) -> dict[str, Any]:
    """Oś czasu: dni, od których obowiązują nowe teksty regulaminów i statutu, oraz ogłoszone zmiany ustawy."""
    db = sqlite3.connect(db_path)
    placeholders = ",".join("?" * len(TIMELINE_WORKS))
    rows = db.execute(f"SELECT work, start, events FROM states WHERE approximate = 0 AND cycle IS NULL "
                      f"AND work IN ({placeholders}) ORDER BY start", TIMELINE_WORKS).fetchall()
    future = db.execute("SELECT DISTINCT effective FROM provisions WHERE effective IS NOT NULL "
                        "AND status = 'po_zmianie' ORDER BY effective").fetchall()
    db.close()
    first = HISTORY_START.isoformat()
    markers = [{"dzien": start, "dzielo": work, "dokument": titles.get(work, work),
                "opis": f"{'Najstarszy tekst w bazie' if start == first else 'Nowy tekst'}: {titles.get(work, work)}",
                "zdarzenie": (json.loads(events) or [""])[0]}
               for work, start, events in rows if start >= first]
    markers += [{"dzien": day, "dzielo": "ustawa-pswin", "dokument": titles.get("ustawa-pswin", "ustawa"),
                 "opis": "Wchodzą w życie ogłoszone zmiany ustawy o szkolnictwie wyższym i nauce",
                 "zdarzenie": ""} for (day,) in future]
    return {"od": HISTORY_START.isoformat(), "znaczniki": sorted(markers, key=lambda marker: marker["dzien"])}


TIMELINE_SLOT = "<!-- znaczniki osi czasu -->"  # miejsce na znaczniki w logowanie.html


def timeline_marks(data: dict[str, Any]) -> str:
    """Znaczniki osi czasu na stronę logowania: każdy dzień nowego tekstu dokumentu uczelni albo zmian ustawy raz,
    z opisem w podpowiedzi. Położenie na osi wylicza skrypt strony (login.js), bo zależy od dzisiejszej daty, a bliskie
    znaczniki łączy w jeden przy danej szerokości osi — stąd data i opis osobno (podpowiedź łączonego znacznika
    wymienia akty dzień po dniu)."""
    marks: list[str] = []
    seen: set[tuple[str, str]] = set()
    for marker in data["znaczniki"]:
        if (marker["dzien"], marker["dzielo"]) in seen:
            continue
        seen.add((marker["dzien"], marker["dzielo"]))
        kind = "ustawa" if marker["dzielo"] == "ustawa-pswin" else "uczelnia"
        day = polish_date(date.fromisoformat(marker["dzien"]))
        description = marker["opis"] + (f" ({marker['zdarzenie']})" if marker.get("zdarzenie") else "")
        marks.append(f'<span class="band-mark" data-day="{html.escape(marker["dzien"])}" data-kind="{kind}" '
                     f'style="--i: {len(marks)}" title="{html.escape(f"{day} {description}")}" '
                     f'data-date="{html.escape(day)}" data-desc="{html.escape(description)}"></span>')
    return "\n        ".join(marks)


def _within(unit: str, wanted: str) -> bool:
    return unit == wanted or unit.startswith(wanted + "/")
