"""Przepisy, które można wyszukać, z okresami obowiązywania i filtrem stanu prawnego na dzień.

Wyszukujemy brzmienia przepisów z bazy wersji oraz własną treść aktów zmieniających uchwalonych na PRz:
- przepisy własne aktu (wejście w życie, przepisy przejściowe, ogłoszenie tekstu jednolitego) — od dnia przyjęcia;
- treść zmian („w regulaminie wprowadza się następujące zmiany: …”) — tylko dopóki baza nie ma tekstu, który te zmiany
  uwzględnia (akt jest „oczekujący” w stanie prawnym); potem to brzmienie jest nieaktualne.
Pomijamy części aktów zmieniających, które kopiują brzmienie regulacji (wpleciony tekst jednolity, załączniki), i akty
zmieniające ustawę: to w większości przepisy innych dziedzin (np. ustawa o zawodzie psychologa), a zmiany ustawy są
w jej tekście ujednoliconym.

Przepis przyjęty, ale jeszcze nieobowiązujący (np. tekst jednolity regulaminu przyjęty w kwietniu, stosowany od
1 października), jest pokazywany jako „jeszcze nie obowiązuje”, jeśli jego brzmienie różni się od dotychczasowego.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass, replace
from datetime import date
from itertools import groupby
from pathlib import Path

import numpy as np
import yaml

from ..versions.store import DB_PATH

SOURCES_PATH = Path("corpus/sources.yaml")
_NO_END = date.max.toordinal()
# Segmenty z własną treścią aktu zmieniającego; pierwszy inny segment zaczyna kopię brzmienia regulacji.
_OWN_SEGMENTS = {"", "akt", "czesc"}
_AMENDS = re.compile(r"wprowadza\s+się\s+(?:następując\w*\s+)?zmian|otrzymuj\w*\s+brzmienie", re.IGNORECASE)
_ELI = ("DU/", "MP/")


@dataclass(frozen=True)
class Entry:
    provision: int  # id w tabeli provisions
    work: str
    unit: str
    label: str
    path: tuple[str, ...]
    text: str
    document: str
    document_title: str  # tytuł dokumentu źródłowego (opis z BIP albo tytuł aktu z ELI)
    valid_from: date | None
    valid_to: date | None
    status: str
    kind: str
    cycle: str | None
    cohort: str | None
    adopted: date | None = None  # dzień przyjęcia dokumentu źródłowego (tylko akty PRz)
    changed: bool = True  # brzmienie różni się od poprzedniej wersji tego przepisu
    page: int | None = None  # strona w pliku PDF dokumentu źródłowego
    # Okres obowiązywania tego brzmienia [since, until): kolejne teksty dokumentu powtarzają niezmienione przepisy.
    since: date | None = None
    until: date | None = None
    since_oldest: bool = False  # `since` to najstarszy tekst dzieła w bazie: brzmienie mogło obowiązywać wcześniej
    # Treść strony WWW jednostki (np. Centrum Języków Obcych), a nie akt prawny: nazwa jednostki i dzień pobrania.
    unit_info: str | None = None
    fetched: date | None = None

    @property
    def parent(self) -> str:
        return parent_of(self.unit)

    @property
    def display(self) -> str:
        """Oznaczenie przepisu dla ludzi: „zal1 fragment 1” → „załącznik nr 1”, „czesc § 2” → „§ 2”."""
        label = re.sub(r"\bzal(\d+[a-z]?)(?:-\d+)?\b", r"załącznik nr \1", self.label)
        label = re.sub(r"\bzal(?:-\d+)?\b", "załącznik", label)
        label = re.sub(r"\s*\b(?:fragment|tekst) \d+\b", "", label)
        label = re.sub(r"\bczesc\s+", "", label)
        # „akt § 2” w regulaminie to przepis uchwały przyjmującej regulamin, w akcie zmieniającym — samego aktu
        label = re.sub(r"\bakt\s+(?=§)", "akt przyjmujący, " if self.kind == "przepis" else "", label)
        # Tekst ujednolicony: „art. 179 (brzmienie po zmianie) ust. 1 (brzmienie po zmianie)” → jedno określenie na końcu.
        for marker in (" (brzmienie po zmianie)", " (brzmienie przed zmianą)"):
            if marker in label:
                label = label.replace(marker, "") + marker
        return label.strip(" ,") or WHOLE_DOCUMENT

    @property
    def is_file(self) -> bool:
        """Przepis z osobnego pliku z okresem obowiązywania (cennik, porozumienie, zarządzenie na rok akademicki)."""
        return self.unit.startswith("plik:")

    def document_name(self, work_title: str) -> str:
        """Krótka nazwa dokumentu źródłowego dla ludzi; sam „Załącznik nr 3” dostaje nazwę dzieła."""
        name = short_document_title(self.document_title)
        if re.fullmatch(r"Załącznik(?: nr \d+[a-z]?)?", name):
            return f"{work_title}, {name[0].lower()}{name[1:]}"
        return name


WHOLE_DOCUMENT = "treść dokumentu"  # oznaczenie fragmentu dokumentu bez paragrafów
_NAME_CHARS = 90
_PERIOD = re.compile(r"\s*\(((?:semestr|rok akademicki|rekrutacja|okres|wakacje)[^()]*)\)$", re.IGNORECASE)
_PARTIES = re.compile(r",?\s*(?:zawart\w*\s+)?(?:po)?między\s+Rektorem\b.*?\bSamorządem\s+Studenckim"
                      r"(?:\s+Politechniki\s+Rzeszowskiej)?", re.IGNORECASE)
_SIGNED = re.compile(r",?\s*(?:zawart\w*\s+)?(?:w\s+dniu|z\s+dnia)\s+\d{1,2}\s+\w+\s+\d{4}\s*r\.?,?(?:\s+zawart\w*)?",
                     re.IGNORECASE)
_UNIVERSITY = re.compile(r"\s+(?:Politechniki\s+Rzeszowskiej|PRz)(?:\s+im\.\s+Ignacego\s+Łukasiewicza)?(?=[\s,.)]|$)")
_SEMESTER_YEAR = re.compile(r"(semestr\w*\s+(?:zimow|letni)\w*)\s+w\s+roku\s+akademickim\s+(\d{4}/\d{4})",
                            re.IGNORECASE)


def short_document_title(title: str) -> str:
    """„Porozumienie zawarte w dniu 28 października 2026 r., pomiędzy Rektorem Politechniki Rzeszowskiej … a Samorządem
    Studenckim … w sprawie stypendium rektora … w semestrze zimowym w roku akademickim 2026/2027 (semestr zimowy
    2026/2027)” → „Porozumienie w sprawie stypendium rektora w semestrze zimowym 2026/2027”. Pełny tytuł zostaje
    w nagłówku dla modelu."""
    period = _PERIOD.search(title)
    body = title[: period.start()] if period else title
    body = _sentence_case(body.strip())
    for pattern in (_PARTIES, _SIGNED, _UNIVERSITY):
        body = pattern.sub("", body)
    body = _SEMESTER_YEAR.sub(r"\1 \2", body)
    body = re.sub(r"\s+", " ", body).strip(" ,.")
    if len(body) > _NAME_CHARS:
        body = body[:_NAME_CHARS].rsplit(" ", 1)[0].rstrip(" ,;–-") + "…"
    if period and not _implied(period.group(1), body):
        body += f" ({period.group(1)})"
    return body


def _implied(period: str, body: str) -> bool:
    """Czy tytuł już mówi to, co dopisany okres: „… w roku akademickim 2026/2027 (rok akademicki 2026/2027)”."""
    year = re.search(r"\d{4}(?:/\d{4})?", period)
    if year is None or year.group(0) not in body:
        return False
    kind = period.split()[0].lower()
    if kind == "semestr":
        return re.search(r"semestr", body, re.IGNORECASE) is not None
    if kind == "rekrutacja":
        return re.search(r"rekrutac", body, re.IGNORECASE) is not None
    return True


def _sentence_case(text: str) -> str:
    """„DOCHÓD UPRAWNIAJĄCY STUDENTA … W ROKU AKADEMICKIM 2024/2025” → „Dochód uprawniający studenta …”; skróty
    i liczby rzymskie (PRz, VII) zostają."""
    words = text.split(" ")
    if not (words[0].isupper() and sum(char.isalpha() for char in words[0]) >= 3):
        return text  # tylko tytuł zaczynający się wersalikami; „Program ERASMUS+” zostaje
    lowered = " ".join(word if not word.isupper() or re.fullmatch(r"[IVX]{2,}\W*", word) else word.lower()
                       for word in words)
    return lowered[:1].upper() + lowered[1:]


class Catalog:
    def __init__(self, entries: list[Entry], titles: dict[str, str], short: dict[str, str] | None = None) -> None:
        self.entries = entries
        self.titles = titles  # pełne tytuły dzieł (dla modelu)
        self.short = short or titles  # krótkie nazwy dla ludzi: „Regulamin studiów”
        self.works = sorted({entry.work for entry in entries})
        self.start = np.array([e.valid_from.toordinal() if e.valid_from else 0 for e in entries], dtype=np.int64)
        self.end = np.array([e.valid_to.toordinal() if e.valid_to else _NO_END for e in entries], dtype=np.int64)
        self.adopted = np.array([e.adopted.toordinal() if e.adopted else _NO_END for e in entries], dtype=np.int64)
        self.cycles = sorted({e.cycle for e in entries if e.cycle})
        self.cycle = np.array([self.cycles.index(e.cycle) if e.cycle else -1 for e in entries], dtype=np.int64)
        # Przyszłe brzmienia, które warto pokazać: przepisy (nie akty), bez cyklu kształcenia, z nową treścią.
        self.announceable = np.array([e.kind == "przepis" and not e.cycle and e.changed for e in entries])
        # Brzmienie po zmianie bez znanej daty wejścia w życie („z dniem określonym w komunikacie”): zawsze przyszłe.
        self.undated_change = np.array([e.status == "po_zmianie" and e.adopted is None for e in entries])
        self.by_parent: dict[tuple[str, str], list[int]] = {}
        self.by_unit: dict[tuple[str, str], list[int]] = {}  # wersje przepisu; „po zmianie” razem z obecną
        self.by_document: dict[str, list[int]] = {}
        for index, entry in enumerate(entries):
            self.by_parent.setdefault((entry.work, entry.parent), []).append(index)
            self.by_unit.setdefault((entry.work, entry.unit.replace("@po_zmianie", "")), []).append(index)
            self.by_document.setdefault(entry.document, []).append(index)

    @classmethod
    def load(cls, db_path: Path = DB_PATH, sources_path: Path = SOURCES_PATH) -> Catalog:
        db = sqlite3.connect(db_path)
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT p.*, d.title AS document_title, d.origin, d.act_date AS adopted, d.unit_info, d.fetched "
            "FROM provisions p JOIN documents d ON d.id = p.document ORDER BY p.id"
        ).fetchall()
        windows = _pending_windows(db)
        db.close()
        entries = [_entry(row) for row in rows if row["kind"] == "przepis"]
        acts = [row for row in rows if row["kind"] == "akt" and not str(row["origin"]).startswith(_ELI)]
        for _, group in groupby(acts, key=lambda row: row["document"]):
            entries += _act_entries(own_act_rows(list(group)), windows)
        sources = yaml.safe_load(sources_path.read_text(encoding="utf-8"))
        titles = {work: spec.get("title", work) for work, spec in sources["works"].items()}
        short = {work: spec.get("short") or titles[work] for work, spec in sources["works"].items()}
        return cls(_mark_changes(sorted(entries, key=lambda entry: entry.provision)), titles, short)

    def in_force(self, day: date, cohort: str | None = None) -> np.ndarray:
        """Maska przepisów obowiązujących w dniu `day`. Akty według cyklu kształcenia tylko dla podanego rocznika.

        Brzmienia „po zmianie” z tekstu ujednoliconego ustawy też tu są: to zmiany już ogłoszone, które wejdą w życie
        później (`upcoming` je oznacza)."""
        ordinal = day.toordinal()
        cycle = self.cycles.index(cohort) if cohort in self.cycles else -2
        return (self.start <= ordinal) & (ordinal < self.end) & ((self.cycle == -1) | (self.cycle == cycle))

    def upcoming(self, day: date) -> np.ndarray:
        """Przepisy przyjęte do dnia `day`, które zaczną obowiązywać później (z nowym brzmieniem)."""
        ordinal = day.toordinal()
        # `ordinal < end`: przyszłe brzmienie z tekstu jednolitego przestaje być „zapowiedzią”, gdy zastąpi go nowszy tekst.
        adopted_not_applied = self.announceable & (self.adopted <= ordinal) & (ordinal < self.start) & (ordinal < self.end)
        return adopted_not_applied | (self.undated_change & (self.start <= ordinal) & (ordinal < self.end))

    def latest_cycle(self, day: date) -> np.ndarray:
        """Przepisy najnowszego cyklu kształcenia ogłoszonego do dnia `day` — gdy rocznik pytającego nie jest znany."""
        ordinal = day.toordinal()
        announced = (self.cycle >= 0) & (self.start <= ordinal)
        if not announced.any():
            return announced
        return announced & (self.cycle == self.cycle[announced].max())

    def header(self, entry: Entry) -> str:
        """Kontekst przepisu dla wyszukiwania: dokument i rozdział, a w aktach zmieniających i samodzielnych plikach
        (porozumienia na semestr, cenniki akademików) — tytuł dokumentu: bez niego „opłata … dla studentów studiów
        niestacjonarnych” z cennika akademika wygląda jak przepis o czesnym."""
        parts = [self.titles.get(entry.work, entry.work)]
        if entry.kind == "akt" or entry.unit.startswith("plik:"):
            parts.append(entry.document_title)
        parts += entry.path
        return " › ".join(part for part in parts if part)


def parent_of(unit: str) -> str:
    """Paragraf albo artykuł, do którego należy przepis: „zal24/§2/ust1” → „zal24/§2”, „art179/ust1” → „art179”."""
    parts = unit.split("/")
    top = next((i for i, part in enumerate(parts) if part.startswith(("§", "art"))), len(parts) - 1)
    return "/".join(parts[: top + 1])


def own_act_rows(rows: list[sqlite3.Row]) -> list[sqlite3.Row]:
    """Własna treść aktu zmieniającego: przepisy od początku dokumentu do pierwszego załącznika lub wplecionego tekstu."""
    taken = []
    for row in rows:
        if _segment(row["unit"]) in _OWN_SEGMENTS:
            taken.append(row)
        elif taken:
            break
    return taken


def _act_entries(rows: list[sqlite3.Row], windows: dict[tuple[str, str], tuple[date, date | None]]) -> list[Entry]:
    """Przepisy aktu zmieniającego; treść zmian tylko w okresie, w którym akt jest oczekujący."""
    amending = {row["unit"] for row in rows if parent_of(row["unit"]) == row["unit"] and _AMENDS.search(row["text"])}
    entries = []
    for row in rows:
        entry = _entry(row)
        if parent_of(entry.unit) in amending and not entry.cycle:
            window = windows.get((entry.work, entry.label.split(",")[0].strip()))
            if window is None:
                continue  # zmiany od razu weszły do tekstu, z którego baza bierze brzmienie
            entry = replace(entry, valid_from=window[0], valid_to=window[1])
        entries.append(entry)
    return entries


def _pending_windows(db: sqlite3.Connection) -> dict[tuple[str, str], tuple[date, date | None]]:
    """Okres, w którym akt jest oczekujący: (dzieło, nazwa aktu) → [pierwszy dzień, dzień końca)."""
    windows: dict[tuple[str, str], tuple[date, date | None]] = {}
    for row in db.execute("SELECT work, start, end, pending FROM states WHERE cycle IS NULL ORDER BY start"):
        start, end = date.fromisoformat(row["start"]), _day(row["end"])
        for name in json.loads(row["pending"] or "[]"):
            first = windows.get((row["work"], name), (start, end))[0]
            windows[(row["work"], name)] = (first, end)
    return windows


def _mark_changes(entries: list[Entry]) -> list[Entry]:
    """Oznacza wersje, których brzmienie jest takie samo jak w poprzedniej wersji tego przepisu, i ustala okres
    obowiązywania brzmienia: wersje następujące bezpośrednio po sobie z tą samą treścią to jedno brzmienie
    (np. § 46 ust. 8 regulaminu studiów brzmi tak samo w tekstach z 2021, 2023 i 2026 r.)."""
    oldest: dict[str, date] = {}
    for entry in entries:
        if entry.valid_from and (entry.work not in oldest or entry.valid_from < oldest[entry.work]):
            oldest[entry.work] = entry.valid_from
    runs: list[list[Entry]] = []
    last_run: dict[tuple[str, str, str | None], list[Entry]] = {}  # tabele opłat różnych cykli mają te same numery
    for entry in sorted(entries, key=lambda e: (e.valid_from or date.min, e.provision)):
        key = (entry.work, entry.unit, entry.cycle)
        run = last_run.get(key)
        if run is not None and run[-1].text == entry.text and run[-1].valid_to == entry.valid_from:
            run.append(replace(entry, changed=False))
            continue
        last_run[key] = [entry]
        runs.append(last_run[key])
    result = []
    for run in runs:
        since, until = run[0].valid_from, run[-1].valid_to
        from_oldest = since is not None and since == oldest.get(run[0].work)
        result += [replace(entry, since=since, until=until, since_oldest=from_oldest) for entry in run]
    return sorted(result, key=lambda entry: entry.provision)


def _segment(unit: str) -> str:
    """Segment dokumentu z id przepisu aktu: „akt:93-2020/akt/§1” → „akt”, „akt:28-2026/§4” → „”."""
    first = unit.split("/")[1] if "/" in unit else ""
    if first.startswith(("§", "art")):
        return ""
    if first.startswith(("tekst", "fragment")):
        return "fragment"  # tekst bez struktury w części głównej, np. nagłówek wplecionego tekstu jednolitego
    return first


def _entry(row: sqlite3.Row) -> Entry:
    eli = str(row["origin"]).startswith(_ELI)
    valid_from, valid_to = _day(row["valid_from"]), _day(row["valid_to"])
    adopted = None if eli else _day(row["adopted"])
    effective = _day(row["effective"]) if "effective" in row.keys() else None
    if effective and row["status"] == "po_zmianie":
        # Brzmienie znane od dnia tekstu, obowiązuje od dnia wejścia w życie zmiany (najwcześniej od dnia tekstu).
        valid_from, adopted = max(effective, valid_from) if valid_from else effective, valid_from
    elif effective and row["status"] == "przed_zmiana":
        valid_to = min(effective, valid_to) if valid_to else effective
    return Entry(
        provision=row["id"], work=row["work"], unit=row["unit"], label=row["label"],
        path=tuple(json.loads(row["path"] or "[]")), text=row["text"], document=row["document"],
        document_title=row["document_title"] or "", valid_from=valid_from, valid_to=valid_to,
        status=row["status"] or "", kind=row["kind"], cycle=row["cycle"], cohort=row["cohort"], adopted=adopted,
        page=row["page"], unit_info=row["unit_info"] if "unit_info" in row.keys() else None,
        fetched=_day(row["fetched"]) if "fetched" in row.keys() else None,
    )


def _day(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None
