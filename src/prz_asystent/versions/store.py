"""Baza wersji przepisów (SQLite): brzmienie każdego przepisu z okresem obowiązywania [od, do).

Gdy dla okresu nie ma oficjalnego tekstu, stan prawny bierze brzmienie z ostatniego dostępnego tekstu i jest
oznaczony jako przybliżony, z listą aktów, których zmian ten tekst nie uwzględnia. Dokładne brzmienia z takich
okresów składa Etap 4b.
"""

from __future__ import annotations

import json
import re
import sqlite3
from bisect import insort
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from difflib import SequenceMatcher
from itertools import groupby
from pathlib import Path
from typing import Any

from ..corpus import timeline
from ..corpus.inventory import Document
from ..structure.parser import Chunk
from . import amend as amending
from . import references

DB_PATH = Path("data/korpus.sqlite")
ChunkLoader = Callable[[Document], list[Chunk]]
TextLoader = Callable[[Document], str]  # treść aktu zmieniającego (linie z PDF)

SCHEMA = """
CREATE TABLE documents (id TEXT PRIMARY KEY, work TEXT, role TEXT, title TEXT, act_number TEXT, act_date TEXT,
                        start TEXT, path TEXT, origin TEXT, filename TEXT, unit_info TEXT, fetched TEXT);
CREATE TABLE states (work TEXT, start TEXT, end TEXT, source TEXT, approximate INTEGER, pending TEXT, events TEXT,
                     cycle TEXT, scope TEXT);
CREATE TABLE provisions (id INTEGER PRIMARY KEY, work TEXT, unit TEXT, label TEXT, path TEXT, text TEXT,
                         page INTEGER, document TEXT, valid_from TEXT, valid_to TEXT, status TEXT, kind TEXT,
                         cycle TEXT, cohort TEXT, effective TEXT);
CREATE TABLE refs (provision INTEGER, raw TEXT, target_work TEXT, target_unit TEXT, resolved INTEGER,
                   suspicious TEXT);
CREATE TABLE definitions (provision INTEGER, work TEXT, term TEXT, text TEXT);
CREATE INDEX provisions_unit ON provisions (work, unit);
CREATE INDEX provisions_time ON provisions (work, valid_from, valid_to);
CREATE INDEX refs_provision ON refs (provision);
"""
_ATTACHMENT_NUMBER = re.compile(r"Załącznik\s+nr\s+(\d+[a-z]?)", re.IGNORECASE)


@dataclass
class Row:
    work: str
    unit: str  # np. „§54/ust3”, „zal13/§2”, „akt:28-2026/§1”
    label: str
    path: list[str]
    text: str
    page: int
    document: str
    valid_from: date | None
    valid_to: date | None = None  # wyłącznie: przepis obowiązuje do dnia poprzedniego
    status: str = ""  # „przed_zmiana” / „po_zmianie” w tekście ujednoliconym
    kind: str = "przepis"  # „przepis” albo „akt” (treść aktu zmieniającego)
    cycle: str | None = None  # dla aktów obowiązujących według cyklu kształcenia
    effective: date | None = None  # tekst ujednolicony: od kiedy obowiązuje brzmienie po zmianie (i do kiedy przed)
    note: str = ""  # tekst jednolity: przypis z datą wejścia w życie brzmienia po zmianie


# Zmiany nanoszone ręcznie (corpus/zmiany_reczne.yaml): id aktu zmieniającego → punkty aktu i zmiany przepisów.
ManualChanges = dict[str, dict[str, Any]]

@dataclass
class State:
    work: str
    start: date
    end: date | None
    source: str | None  # dokument, z którego pochodzi brzmienie
    approximate: bool  # brzmienie z wcześniejszego tekstu, bez zmian z `pending`
    pending: list[str] = field(default_factory=list)
    events: list[str] = field(default_factory=list)
    cycle: str | None = None
    # Przepisy, których dotyczą zmiany z `pending` („zal8/”, „§29”); None — mogą dotyczyć każdego przepisu.
    scope: list[str] | None = None


@dataclass
class WorkVersions:
    rows: list[Row]
    states: list[State]
    # Składanie brzmień z aktów zmieniających: zmiany, których nie naniesiono, i porównania z tekstami jednolitymi.
    problems: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)
    # Osobne pliki załączników, które akt zmieniający wprowadził jako nowe brzmienie załącznika dzieła
    # („otrzymuje brzmienie określone w załączniku do niniejszego zarządzenia”): nie trafiają już jako „plik:…”.
    attachments_used: set[str] = field(default_factory=set)


def work_versions(
    work_id: str, work: dict[str, Any], docs: list[Document], load: ChunkLoader, history_start: date,
    text_of: TextLoader | None = None, manual: ManualChanges | None = None,
) -> WorkVersions:
    """Wszystkie wersje przepisów dzieła: brzmienia, akty zmieniające i samodzielne załączniki. Z `text_of` brzmienia
    z okresów bez tekstu jednolitego są składane z aktów zmieniających (Etap 4b)."""
    if work.get("versioning") == "kohorta":
        return _cohort_versions(work_id, docs, load)
    result = _timeline_versions(work_id, docs, load, history_start, text_of, _anchor(work.get("title", "")),
                                manual or {})
    result.rows += _act_rows(work_id, docs, load, result.attachments_used)
    result.rows = _apply_attachments(work_id, docs, load, result.rows, result.attachments_used)
    if work.get("until_next"):
        result.rows = _until_next(result.rows)
    return result


def _until_next(rows: list[Row]) -> list[Row]:
    """Brzmienia z okresem („rekrutacja na rok 2026/2027”: od uchwały do końca naboru) obowiązują też po jego końcu,
    aż do początku następnych; ostatnie — bez końca. Nakładające się okresy (nowe zasady przed końcem naboru) zostają."""
    starts = sorted({row.valid_from for row in rows if row.kind == "przepis" and row.valid_from})
    for row in rows:
        if row.kind != "przepis" or row.valid_from is None or row.valid_to is None:
            continue
        following = next((day for day in starts if day > row.valid_from), None)
        if following is None:
            row.valid_to = None
        elif following > row.valid_to:
            row.valid_to = following
    return rows


def _timeline_versions(work_id: str, docs: list[Document], load: ChunkLoader, history_start: date,
                       text_of: TextLoader | None = None, anchor: str | None = None,
                       manual: ManualChanges | None = None) -> WorkVersions:
    manual = manual or {}
    groups = [(start, list(group)) for start, group in groupby(timeline.events(docs), key=lambda e: e.start)]
    # Zaczynamy od stanu obowiązującego na początku obsługiwanej historii.
    first = max((i for i, (start, _) in enumerate(groups) if start <= history_start), default=0)
    groups = groups[first:]
    by_id = {document.id: document for document in docs}
    result = WorkVersions([], [])
    open_rows: dict[str, Row] = {}
    source: Document | None = None
    current: amending.State | None = None  # bieżące brzmienie: tekst źródłowy z naniesionymi zmianami
    assembled = False  # czy od ostatniego tekstu źródłowego naniesiono zmiany
    pending: list[str] = []
    scopes: dict[str, list[str] | None] = {}  # akt z `pending` → przepisy, których dotyczą jego nienaniesione zmiany
    undo: dict[str, tuple[str, dict[str, tuple[Chunk | None, str | None]]]] = {}  # akt → przepisy sprzed jego zmian
    later: dict[date, list[tuple[Document, set[str] | None]]] = {}  # odroczone punkty aktów wchodzących etapami
    # Akty naniesione od ostatniego tekstu źródłowego (z punktami: wszystkie / tylko te / bez tych).
    since_source: list[tuple[Document, set[str] | None, frozenset[str]]] = []
    texts: dict[str, str] = {}

    def apply(document: Document, points: set[str] | None = None,
              skip: frozenset[str] = frozenset()) -> amending.Result:
        if document.id not in texts:
            texts[document.id] = text_of(document)
        attachments: dict[str, list[Chunk]] = {}
        for chunk in load(document):
            if chunk.segment.startswith("zal"):
                attachments.setdefault(chunk.segment, []).append(chunk)
        separate = _separate_attachment(document, attachments)
        if separate is not None:
            attachments["zal"] = [replace(chunk, id=f"zal/{chunk.id}", segment="zal") for chunk in load(separate)]
        top = amending.ARTICLES if any(unit.startswith("art") for unit in current.chunks) else amending.PARAGRAPHS
        own = anchor if document.source == "eli" else None
        by_hand = manual.get(document.id)
        if by_hand:
            skip = skip | frozenset(str(point) for point in by_hand["punkty"])
        applied = amending.amend(current, texts[document.id], document.id, attachments, top, own, points, skip)
        if by_hand and (points is None or {str(point) for point in by_hand["punkty"]} & points):
            amending.apply_manual(applied, by_hand["zmiany"], document.id)
        if separate is not None and any(state_doc == document.id and unit.startswith("zal")
                                        and applied.state.chunks[unit].text in separate_texts(separate)
                                        for unit, state_doc in applied.state.documents.items()):
            result.attachments_used.add(separate.id)
        return applied

    def separate_texts(document: Document) -> set[str]:
        return {chunk.text for chunk in load(document)}

    def _separate_attachment(document: Document, own: dict[str, list[Chunk]]) -> Document | None:
        """Osobny plik jedynego załącznika aktu (na BIP obok aktu), gdy w pliku aktu załącznika nie ma: segment bez
        numeru ma najwyżej rozdzielnik („Otrzymują: …”). Np. nowe zasady przyznawania miejsc w DS z zarządzenia
        39/2026, nowy Regulamin nagród z zarządzenia 117/2021."""
        if own.get("zal1") or sum(len(chunk.text) for chunk in own.get("zal", [])) >= 300:
            return None
        # Plik z własnym okresem na BIP (np. kryteria stypendium rektora od 1.10.2026 z zarządzenia 85/2025) wchodzi
        # przez `_apply_attachments` od swojej daty, a nie od wejścia w życie aktu.
        files = [d for d in docs if d.role == "zalacznik" and d.path and d.text_layer
                 and not (d.label_valid_from or d.label_valid_to) and timeline.parent_act(d, docs) is document]
        return files[0] if len(files) == 1 else None

    def record(name: str, applied: amending.Result) -> None:
        """Wynik naniesienia aktu: nienaniesione zmiany zostawiają brzmienie przybliżone (w ich zakresie)."""
        result.problems.extend(message for problem in applied.problems
                               if (message := f"{name}: {problem}") not in result.problems)
        if applied.absent:
            if (note := f"{work_id} ({name}): akt nie zmienia tekstu dzieła") not in result.checks:
                result.checks.append(note)
        elif applied.problems or not (applied.applied or applied.skipped):
            pending.append(name)
            # Zakres jest znany, gdy każda nienaniesiona zmiana wskazuje przepis — także gdy nie naniesiono żadnej
            # (np. jedyna zmiana dotyczy załącznika do umowy, którego nie ma w bazie).
            known = bool(applied.scopes) and None not in applied.scopes
            scopes[name] = [scope for scope in applied.scopes if scope] if known else None

    issued_on: dict[str, date | None] = {}

    def issued(document: Document) -> date | None:
        """Dzień ogłoszenia aktu z ELI (z nagłówka Dziennika Ustaw), dla pozostałych — dzień wydania."""
        if document.id not in issued_on:
            day = None
            if document.source == "eli" and text_of is not None and _amendable(document):
                texts.setdefault(document.id, text_of(document))
                day = amending.published(texts[document.id])
            issued_on[document.id] = day or document.act_date
        return issued_on[document.id]

    def plan_of(document: Document) -> amending.Schedule:
        texts.setdefault(document.id, text_of(document))
        own = anchor if document.source == "eli" else None
        return amending.schedule(texts[document.id], own or amending.INTRO)

    # Zmiany, które wchodzą w życie wcześniej niż reszta aktu (np. „z dniem następującym po dniu ogłoszenia”, gdy
    # ustawa — po 14 dniach): nanosimy je w ich dniu, a w dniu aktu tylko pozostałe.
    plans: dict[str, amending.Schedule] = {}
    moved: set[str] = set()  # akty, których cała część dotycząca dzieła wchodzi w życie wcześniej niż akt
    for start, group in list(groups) if text_of is not None else []:
        for event in group:
            if event.text is not None or event.reverts or not _amendable(event.document):
                continue
            plan = plans[event.document.id] = plan_of(event.document)
            if plan.unclear or plan.unknown_whole:
                continue
            early = [(day, points) for day, points in plan.later.items() if groups[0][0] <= day < start]
            if plan.whole and groups[0][0] <= plan.whole < start:
                early, moved = [(plan.whole, None)], moved | {event.document.id}
            for day, points in early:
                later.setdefault(day, []).append((event.document, points))
                _add_day(groups, day)

    # Przepisy z ostatniego tekstu źródłowego i wiersze dodane od tego czasu z aktów zmieniających: kolejny tekst
    # jednolity sprawdza, czy złożone zmiany naprawdę weszły w życie.
    base_rows: dict[str, Row] = {}
    interim: dict[str, list[Row]] = {}
    index = 0
    while index < len(groups):
        start, group = groups[index]
        texted = next((event for event in group if event.text is not None), None)
        if texted is not None:
            official = [chunk for chunk in load(texted.text) if chunk.segment != "obwieszczenie"]
            # Akty wydane po ogłoszeniu tekstu, choć obowiązujące wcześniej (z mocą wsteczną): tekstu w nich nie ma.
            late = [entry for entry in since_source if _after_text(entry[0], texted.text, issued(entry[0]))]
            # Tekst z Dziennika Ustaw zawiera już zmiany wchodzące w życie później (brzmienia „po zmianie” z datą
            # w przypisie), więc odroczone punkty aktów wydanych przed nim nie czekają na naniesienie.
            for day in list(later):
                later[day] = [(document, points) for document, points in later[day]
                              if document.source != "eli" or _after_text(document, texted.text, issued(document))]
            if interim and (texted.text.role == "tekst_jednolity" or texted.document.role == "zmiana"):
                _roll_back(result, official, base_rows, interim, open_rows, texted.text,
                           {document.id for document, _, _ in late})
            consolidated = texted.text.role == "tekst_jednolity" or texted.document.role == "zmiana"
            if current is not None and assembled and consolidated:  # nowy regulamin (akt bazowy) to inny tekst
                # Uchwała „w sprawie zmian … i tekstu jednolitego” sama też coś zmienia: porównujemy po jej zmianach.
                compared = current
                if text_of is not None and texted.document.id != texted.text.id and _amendable(texted.document):
                    compared = amending.amend(current, text_of(texted.document), texted.document.id, {}).state
                skipped = {unit for document, _, _ in late for unit in undo.get(_act_name(document), ("", {}))[1]}
                result.checks.append(_compare(work_id, compared, official, texted.text, start, skipped))
            # Tekst jednolity zawiera sam regulamin; przepisy uchwały, która go przyjęła („akt/§2” — np. przejściowe dla
            # studentów z wcześniejszych roczników), obowiązują dalej, dopóki nowy akt bazowy ich nie uchyli.
            official_ids = {chunk.id for chunk in official}
            kept = {} if current is None or not consolidated else {
                unit: (chunk, current.documents[unit]) for unit, chunk in current.chunks.items()
                if unit.startswith("akt/") and unit not in official_ids}
            source, pending, assembled, undo, since_source = texted.text, [], False, {}, []
            current = amending.State({unit: chunk for unit, (chunk, _) in kept.items()} | {c.id: c for c in official},
                                     {unit: origin for unit, (_, origin) in kept.items()}
                                     | {c.id: source.id for c in official})
            for document, points, skip in late if text_of is not None else []:
                applied = apply(document, points, skip)
                undo[_act_name(document)] = (document.id, _changed(current, applied.state))
                current, assembled = applied.state, True
                since_source.append((document, points, skip))
                record(_act_name(document), applied)
        names = [_event_name(event) for event in group]
        for event in group:
            if texted is not None and (event is texted or not _after_text(event.document, texted.text,
                                                                          issued(event.document))):
                continue  # tekst źródłowy zawiera zmiany z tego dnia
            name = _act_name(event.document)
            if event.reverts:
                if name in pending:
                    # Koniec przepisu czasowego, którego tekst źródłowy i tak nie zawierał: brzmienie znów jest dokładne.
                    pending.remove(name)
                elif name in undo and current is not None and (restored := _revert(current, *undo.pop(name))):
                    current = restored  # przepis czasowy naniesiony z aktu wygasa: wracają brzmienia sprzed aktu
                else:
                    pending.append(_event_name(event))  # złożone brzmienie zawiera przepis, który właśnie wygasł
            elif _in_text(event.document, source, issued(event.document)):
                continue  # zmiana ogłoszona przed tekstem z Dziennika Ustaw jest w nim jako brzmienie „po zmianie”
            elif text_of is not None and current is not None and _amendable(event.document):
                plan = plans.get(event.document.id) or plan_of(event.document)
                if plan.unclear or plan.unknown_whole:
                    # Część zmian wchodzi w życie w dniu, którego nie umiemy ustalić (albo dzień ogłosi dopiero
                    # komunikat): nie nanosimy aktu, żeby żaden przepis nie obowiązywał za wcześnie; ostrzeżenie
                    # dotyczy przepisów, które akt zmienia.
                    reason = "zmiany wchodzą w życie w różnych dniach" if plan.unclear else \
                        "zmiany wchodzą w życie z dniem określonym w komunikacie"
                    result.problems.append(f"{name}: {reason} — brzmienie przybliżone")
                    pending.append(_event_name(event))
                    scopes[_event_name(event)] = _touched(current, apply(event.document))
                    continue
                if event.document.id in moved:
                    continue  # część aktu dotycząca dzieła weszła w życie wcześniej (naniesiona w swoim dniu)
                if plan.whole and plan.whole > start:  # cała część aktu dotycząca dzieła wchodzi w życie później
                    later.setdefault(plan.whole, []).append((event.document, None))
                    _add_day(groups, plan.whole)
                    continue
                elsewhere = frozenset(point for day, points in plan.later.items() if day != start
                                      for point in points) | plan.unknown
                for day, points in plan.later.items():
                    if day > start:
                        later.setdefault(day, []).append((event.document, points))
                        _add_day(groups, day)
                applied = apply(event.document, skip=elsewhere)
                undo[name] = (event.document.id, _changed(current, applied.state))
                current, assembled = applied.state, True
                since_source.append((event.document, None, elsewhere))
                record(_event_name(event), applied)
                if plan.unknown:
                    # Punkty wchodzące w życie z dniem określonym w komunikacie: nienaniesione, ostrzeżenie w ich zakresie.
                    listed = ", ".join(sorted(plan.unknown, key=amending._order))
                    result.problems.append(f"{name}: pkt {listed} wchodzą w życie z dniem określonym w komunikacie "
                                           "— nienaniesione")
                    touched = _touched(current, apply(event.document, set(plan.unknown)))
                    if _event_name(event) not in pending:
                        pending.append(_event_name(event))
                        scopes[_event_name(event)] = touched
                    elif scopes.get(_event_name(event)) is not None:
                        scopes[_event_name(event)] = sorted(set(scopes[_event_name(event)]) | set(touched or []))
            else:
                pending.append(_event_name(event))
        for document, points in later.pop(start, []) if current is not None and text_of is not None else []:
            # Punkty aktu zmieniającego, które wchodzą w życie później niż reszta aktu.
            applied = apply(document, points)
            current, assembled = applied.state, True
            since_source.append((document, points, frozenset()))
            record(_act_name(document), applied)
            names.append(f"{_act_name(document)} (zmiany wchodzące w życie {start.isoformat()})")
        end = groups[index + 1][0] if index + 1 < len(groups) else None
        index += 1
        scope = None if any(scopes.get(name) is None for name in pending) else sorted(
            {unit for name in pending for unit in scopes[name] or []})
        result.states.append(State(work_id, start, end, source.id if source else None,
                                   bool(pending) and source is not None, pending.copy(), names, scope=scope))
        if current is None:
            continue
        for unit, chunk in current.chunks.items():
            document = by_id[current.documents[unit]]
            row = open_rows.get(unit)
            same_text = row is not None and row.text == chunk.text
            if same_text and (texted is None or row.document == document.id):
                continue  # to samo brzmienie: przepis obowiązuje dalej
            if row is not None:
                row.valid_to = start
            open_rows[unit] = _row(work_id, chunk, document, start)
            result.rows.append(open_rows[unit])
            if texted is None:
                interim.setdefault(unit, []).append(open_rows[unit])
        for unit in [unit for unit in open_rows if unit not in current.chunks]:
            open_rows.pop(unit).valid_to = start  # przepisu nie ma w nowym brzmieniu (uchylony albo przenumerowany)
            if texted is None:
                interim.setdefault(unit, [])
        if texted is not None:
            base_rows, interim = dict(open_rows), {}
    return result


def _roll_back(result: WorkVersions, official: list[Chunk], base_rows: dict[str, Row], interim: dict[str, list[Row]],
               open_rows: dict[str, Row], document: Document, late: set[str] = frozenset()) -> None:
    """Zmiany złożone od poprzedniego tekstu, których kolejny tekst jednolity nie zawiera — przepis ma w nim dawne
    brzmienie — najpewniej nie weszły w życie (np. ustawa przesunęła termin, jak przy dyplomach elektronicznych
    z Dz.U. 2023 poz. 2005). Wycofujemy je dla całego okresu: obowiązuje dawne brzmienie. Zmian z aktów wydanych
    po ogłoszeniu tekstu (`late`) tekst nie mógł zawierać — te zostają."""
    expected = {chunk.id: comparable(chunk.text) for chunk in official}
    removed: set[int] = set()
    for unit, rows in interim.items():
        if any(row.document in late for row in rows):
            continue
        before = base_rows.get(unit)
        now = open_rows.get(unit)
        if expected.get(unit) != (comparable(before.text) if before else None):
            continue
        if (comparable(now.text) if now else None) == expected.get(unit):
            continue  # złożone brzmienie i tak wróciło do dawnego (np. przepis czasowy wygasł): historia się zgadza
        removed.update(id(row) for row in rows)
        if before is not None:
            before.valid_to = None
            open_rows[unit] = before
        else:
            open_rows.pop(unit, None)
    if removed:
        result.rows = [row for row in result.rows if id(row) not in removed]
        units = sum(1 for unit, rows in interim.items() if rows and id(rows[0]) in removed)
        result.checks.append(f"{document.work} ({_act_name(document)}): wycofano niepotwierdzone zmiany "
                             f"(przepisów: {units}) — tekst jednolity ma ich dawne brzmienie")


def _add_day(groups: list[tuple[date, list[timeline.Event]]], day: date) -> None:
    """Dzień bez zdarzeń w osi czasu (wchodzą w życie odroczone punkty aktu): osobny stan brzmienia."""
    if all(start != day for start, _ in groups):
        insort(groups, (day, []), key=lambda item: item[0])


def _changed(before: amending.State, after: amending.State) -> dict[str, tuple[Chunk | None, str | None]]:
    """Przepisy zmienione przez akt i ich brzmienia sprzed zmiany (None — przepisu wcześniej nie było)."""
    units = set(before.chunks) | set(after.chunks)
    return {unit: (before.chunks.get(unit), before.documents.get(unit)) for unit in units
            if unit not in before.chunks or unit not in after.chunks
            or before.chunks[unit].text != after.chunks[unit].text}


def _revert(state: amending.State, document: str,
            changed: dict[str, tuple[Chunk | None, str | None]]) -> amending.State | None:
    """Stan po wygaśnięciu przepisu czasowego: brzmienia sprzed aktu. None, gdy któryś z tych przepisów zmienił
    później inny akt — wtedy brzmienie zostaje przybliżone."""
    if any(unit in state.chunks and state.documents.get(unit) != document for unit in changed):
        return None
    restored = state.copy()
    for unit, (chunk, origin) in changed.items():
        if chunk is None:
            restored.chunks.pop(unit, None)
            restored.documents.pop(unit, None)
        else:
            restored.chunks[unit], restored.documents[unit] = chunk, origin or document
    return restored


def _after_text(document: Document, text: Document, issued: date | None = None) -> bool:
    """Czy akt zmieniający ogłoszono (`issued`, inaczej: wydano) po dniu, na który jest tekst (obwieszczenie tekstu
    jednolitego, stan tekstu ujednoliconego) — wtedy tekst go nie zawiera, choć akt może obowiązywać wcześniej."""
    covered = _covered(text)
    day = issued or document.act_date
    return document.role == "zmiana" and day is not None and covered is not None and day > covered


def _in_text(document: Document, source: Document | None, issued: date | None = None) -> bool:
    """Czy zmiana jest już w tekście z Dziennika Ustaw — jednolitym (z datą wejścia w życie w przypisie) albo
    ujednoliconym Kancelarii Sejmu — jako brzmienie „po zmianie”, bo ogłoszono ją przed dniem, na który jest tekst."""
    day = issued or document.act_date
    return (source is not None and source.source == "eli" and source.role in {"tekst_jednolity", "tekst_ujednolicony"}
            and document.role == "zmiana" and day is not None and (covered := _covered(source)) is not None
            and day <= covered)


def _covered(text: Document) -> date | None:
    return text.label_valid_from if text.role == "tekst_ujednolicony" else text.act_date


def _touched(before: amending.State, trial: amending.Result) -> list[str] | None:
    """Przepisy, które akt by zmienił (zakres ostrzeżenia o brzmieniu przybliżonym); None — nie wiadomo."""
    touched = sorted({unit.split("/")[0] for unit in _changed(before, trial.state)})
    return touched + [scope for scope in trial.scopes if scope] or None


def _amendable(document: Document) -> bool:
    """Akty zmieniające z tekstem: uchwały i zarządzenia PRz oraz ustawy i rozporządzenia z ELI."""
    return document.role == "zmiana" and bool(document.path) and bool(document.text_layer)


def _anchor(title: str) -> str | None:
    """Początek części aktu zmieniającego, która dotyczy dzieła: „Ustawa z dnia 20 lipca 2018 r. – Prawo o …” →
    „W ustawie z dnia 20 lipca 2018 r. – Prawo o …” (ustawy zmieniające zmieniają zwykle kilka ustaw naraz)."""
    found = re.match(r"(Ustawa|Rozporządzenie)\s+(.+)", title)
    if found is None:
        return None
    words = (r"W\s+ustawie\s+" if found.group(1) == "Ustawa" else r"W\s+rozporządzeniu\s+")
    words += r"\s+".join(re.escape(word) for word in found.group(2).replace("–", " ").split())
    return words.replace(r"\s+r\.\s+", r"\s+r\.\s*[–-]?\s*")


def comparable(text: str) -> str:
    """Brzmienie do porównania z tekstem jednolitym. Pomijamy łączniki (przeniesienia wyrazów w PDF, np.
    „Informacyjno-Bibliotecznego”) oraz literówki i ślady wklejania w tekstach jednolitych: „..”, „.;”,
    „(uchylony).”, „13)nadzór”, cudzysłowy z aktu zmieniającego („… § 5.””), brak kropki na końcu."""
    for old, new in (("–", ""), ("−", ""), ("-", ""), ("..", "."), (".;", ";"), ("(uchylony).", "(uchylony)"),
                     ("(uchylony);", "(uchylony)"), ("(uchylona).", "(uchylona)"), ("(uchylona);", "(uchylona)")):
        text = text.replace(old, new)
    text = re.sub(r"[„”“\"]", "", text)
    # Teksty jednolite ustawy: odesłania do Dziennika Ustaw są w nich uaktualniane redakcyjnie, a numery przypisów
    # bywają przyklejone do numerów punktów („4)13)wydanie”, „(uchylony)5)”).
    text = re.sub(r"\(Dz\.\s*U\.[^()]*(?:\([^()]*\)[^()]*)*\)", "", text)
    # Numer po znaku interpunkcyjnym to przypis („posiadające:52)”, „z późn. zm.61)”, „…zdrowia.153)”) albo numer
    # punktu („…;\n2) …”); usuwamy jedne i drugie w obu porównywanych tekstach.
    text = re.sub(r"(?<=[).:;,])\s*\d+[a-z]*\)", "", text)
    return "".join(text.split()).rstrip(".")  # bez odstępów: „ust.1” / „ust. 1”, „13)nadzór” / „13) nadzór”


def _compare(work_id: str, assembled: amending.State, official: list[Chunk], document: Document, day: date,
             skipped: set[str] = frozenset()) -> str:
    """Zgodność brzmienia złożonego z aktów zmieniających z tekstem jednolitym (test Etapu 4b). `skipped`: przepisy
    zmienione przez akty, których tekst nie może zawierać (wydane po jego ogłoszeniu)."""
    expected = {chunk.id: comparable(chunk.text) for chunk in official
                if not chunk.id.startswith(("akt", "fragment")) and chunk.id not in skipped}
    got = {unit: comparable(chunk.text) for unit, chunk in assembled.chunks.items() if unit in expected}
    differing = sorted(unit for unit in expected if got.get(unit) != expected[unit])
    same = len(expected) - len(differing)
    # Miara samego składania: przepisy zmienione przez naniesione akty (pozostałe różnice to zwykle zmiany z aktów,
    # których nie ma w korpusie, albo z uchwały przyjmującej tekst jednolity).
    base = max(set(assembled.documents.values()), key=list(assembled.documents.values()).count)
    changed = [unit for unit in expected if unit in got and assembled.documents.get(unit) != base]
    changed_same = sum(1 for unit in changed if got[unit] == expected[unit])
    listed = ", ".join(differing[:12]) + (" …" if len(differing) > 12 else "")
    return (f"{work_id} {day.isoformat()} ({_act_name(document)}): złożone brzmienie zgodne w {same} z "
            f"{len(expected)} przepisów; przepisy zmienione przez naniesione akty zgodne w {changed_same} z "
            f"{len(changed)}" + (f"; różne: {listed}" if differing else ""))


def _act_rows(work_id: str, docs: list[Document], load: ChunkLoader, used: set[str] = frozenset()) -> list[Row]:
    """Treść aktów zmieniających: przydatna w pytaniach „co zmieniła uchwała …” i przepisach przejściowych. Osobny plik
    załącznika aktu (`used`) też należy do treści aktu, jak załącznik w pliku aktu — np. Regulamin nagród z zarządzenia
    117/2021 zostaje dostępny, choć jako załącznik nr 14 obowiązywał tylko do nowego regulaminu (13.01.2022)."""
    rows = []
    for document in docs:
        if document.role != "zmiana" or not document.path or not document.text_layer:
            continue
        start = document.act_date or timeline.start_of(document)
        for chunk in load(document):
            if chunk.segment == "obwieszczenie":
                continue
            rows.append(replace(_row(work_id, chunk, document, start), unit=f"{_act_key(document)}/{chunk.id}",
                                label=f"{_act_name(document)}, {chunk.unit}", kind="akt"))
        for attachment in docs:
            if attachment.id in used and timeline.parent_act(attachment, docs) is document:
                rows += [replace(_row(work_id, chunk, document, start),
                                 unit=f"{_act_key(document)}/zalacznik/{chunk.id}",
                                 label=f"{_act_name(document)}, załącznik {chunk.unit}", kind="akt")
                         for chunk in load(attachment)]
    return rows


def _apply_attachments(work_id: str, docs: list[Document], load: ChunkLoader, rows: list[Row],
                       used: set[str] = frozenset()) -> list[Row]:
    """Samodzielne pliki załączników. Z datą ważności na BIP zastępują w tym okresie załącznik z tekstu jednolitego
    (np. nowe kryteria stypendium rektora od 1.10.2026); pozostałe trafiają pod własną nazwą „plik:…”, o ile akt
    zmieniający nie wprowadził ich już jako brzmienia załącznika (`used`)."""
    for document in docs:
        if document.role != "zalacznik" or not document.path or not document.text_layer or document.id in used:
            continue
        number = next((m.group(1) for label in document.labels if (m := _ATTACHMENT_NUMBER.search(label))), None)
        parent = timeline.parent_act(document, docs)
        start = document.label_valid_from or (timeline.start_of(parent) if parent else None) or document.act_date
        end = document.label_valid_to + timedelta(days=1) if document.label_valid_to else None
        if number and (document.label_valid_from or document.label_valid_to):
            prefix = f"zal{number}/"
            rows = _cut(rows, prefix, start, end)
        else:
            prefix = f"plik:{Path(document.filename or document.id).stem}/"
        # Plik załącznika z własnym nagłówkiem „Załącznik nr 3 …” w treści ma część przepisów w segmencie „zal3”:
        # bez podwójnego przedrostka („zal3/zal3/§2/…”).
        own = f"zal{number}/" if number else None
        rows += [replace(_row(work_id, chunk, document, start), valid_to=end,
                         unit=prefix + (chunk.id[len(own):] if own and chunk.id.startswith(own) else chunk.id))
                 for chunk in load(document)]
    return rows


def _cut(rows: list[Row], prefix: str, start: date | None, end: date | None) -> list[Row]:
    """Usuwa okres [start, end) z przepisów o danym prefiksie (zostają części przed i po)."""
    low, high = start or date.min, end or date.max
    result = []
    for row in rows:
        row_low, row_high = row.valid_from or date.min, row.valid_to or date.max
        if not row.unit.startswith(prefix) or row_high <= low or row_low >= high:
            result.append(row)
            continue
        if row_low < low:
            result.append(replace(row, valid_to=low))
        if row_high > high:
            result.append(replace(row, valid_from=high))
    return result


def _cohort_versions(work_id: str, docs: list[Document], load: ChunkLoader) -> WorkVersions:
    """Akty obowiązujące według cyklu kształcenia (np. wysokość opłat): wersja na każdy cykl. Akt zmieniający
    z wplecionym tekstem jednolitym („Ogłasza się tekst jednolity zarządzenia nr 55/2022”, np. 101/2022) zastępuje
    od dnia wejścia w życie przepisy i tabele swojego cyklu."""
    rows, states = [], []
    current: dict[str, list[Row]] = {}  # cykl → przepisy obowiązującej wersji
    for document in sorted(docs, key=lambda d: d.act_date or date.min):
        if not document.cycle or document.role not in {"akt_bazowy", "zmiana"} or not document.path:
            continue
        start = timeline.start_of(document) or document.act_date
        states.append(State(work_id, start, None, document.id, False, [], [_act_name(document)], document.cycle))
        chunks = load(document)
        for chunk in chunks:
            row = _row(work_id, chunk, document, start)
            if document.role == "zmiana":
                row = replace(row, unit=f"{_act_key(document)}/{chunk.id}", kind="akt")
            rows.append(replace(row, cycle=document.cycle))
            if document.role == "akt_bazowy":
                current.setdefault(document.cycle, []).append(rows[-1])
        embedded = _embedded_consolidated(chunks) if document.role == "zmiana" else []
        if embedded:
            for row in current.get(document.cycle, []):
                row.valid_to = start
            current[document.cycle] = [replace(_row(work_id, chunk, document, start), cycle=document.cycle)
                                       for chunk in embedded]
            rows += current[document.cycle]
    return WorkVersions(rows, states)


def _embedded_consolidated(chunks: list[Chunk]) -> list[Chunk]:
    """Tekst jednolity wpleciony w plik aktu zmieniającego: część „czesc” (bez przedrostka) i numerowane załączniki."""
    main = " ".join(chunk.text for chunk in chunks if not chunk.segment)
    if not re.search(r"Ogłasza\s+się\s+tekst\s+jednolity", main) or not any(c.segment == "czesc" for c in chunks):
        return []
    return [replace(chunk, id=chunk.id.removeprefix("czesc/"), segment="") if chunk.segment == "czesc" else chunk
            for chunk in chunks if chunk.segment == "czesc" or re.fullmatch(r"zal\d+[a-z]?", chunk.segment)]


def _row(work_id: str, chunk: Chunk, document: Document, start: date | None) -> Row:
    status = "po_zmianie" if "@po_zmianie" in chunk.id else "przed_zmiana" if "przed zmianą" in chunk.unit else ""
    return Row(work_id, chunk.id, chunk.unit, chunk.path, chunk.text, chunk.page, document.id, start, status=status,
               note=chunk.note)


def _event_name(event: timeline.Event) -> str:
    name = _act_name(event.document)
    return f"koniec przepisu czasowego z: {name}" if event.reverts else name


def _act_name(document: Document) -> str:
    if document.source == "eli":
        return document.act_number or document.origin
    if document.act_kind and document.act_number:
        return f"{document.act_kind.capitalize()} nr {document.act_number}"
    return document.labels[0] if document.labels else document.id


def _act_key(document: Document) -> str:
    raw = document.origin if document.source == "eli" else document.act_number or Path(document.filename or "").stem
    return "akt:" + re.sub(r"[^\w]+", "-", raw).strip("-")


# --- zapis bazy ---


def write(db_path: Path, documents: list[Document], versions: dict[str, WorkVersions]) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    # Programy studiów, plany i karty przedmiotów są w osobnym magazynie (data/studia.sqlite, prz_asystent.studia).
    db_path.unlink(missing_ok=True)
    db = sqlite3.connect(db_path)
    db.executescript(SCHEMA)
    db.executemany(
        "INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(d.id, d.work, d.role, d.labels[0] if d.labels else "", d.act_number, _iso(d.act_date),
          _iso(timeline.start_of(d)), d.path, d.origin, d.filename, d.unit_info, _iso(d.fetched)) for d in documents],
    )
    rows: list[Row] = []
    for work in versions.values():
        # Brzmienie bez daty początku obowiązywałoby w wyszukiwaniu w każdym dniu (także obok nowszego brzmienia),
        # więc nie trafia do bazy; datę uzupełnia się w corpus/overrides.yaml.
        undated = sorted({row.document for row in work.rows if row.valid_from is None})
        for document in undated:
            print(f"Pominięto brzmienia bez daty początku obowiązywania: {document} (uzupełnij datę w overrides.yaml)")
        rows += [row for row in work.rows if row.valid_from is not None]
        db.executemany(
            "INSERT INTO states VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(s.work, _iso(s.start), _iso(s.end), s.source, int(s.approximate), json.dumps(s.pending, ensure_ascii=False),
              json.dumps(s.events, ensure_ascii=False), s.cycle, None if s.scope is None else json.dumps(s.scope))
             for s in work.states],
        )
    db.executemany(
        "INSERT INTO provisions VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(number, r.work, r.unit, r.label, json.dumps(r.path, ensure_ascii=False), r.text, r.page, r.document,
          _iso(r.valid_from), _iso(r.valid_to), r.status, r.kind, r.cycle, references.cohort_note(r.text),
          _iso(r.effective))
         for number, r in enumerate(rows, start=1)],
    )
    _write_links(db, rows)
    db.commit()
    return db


def _write_links(db: sqlite3.Connection, rows: list[Row]) -> None:
    """Odesłania (z rozwiązaniem celu i kontrolą pojęcia) oraz definicje."""
    prefixes: dict[str, set[str]] = {}  # dokument lub dzieło → id jednostek i ich prefiksy
    texts: dict[tuple[str, str], str] = {}  # (dokument lub dzieło, id lub prefiks) → treść pierwszej pasującej
    for row in rows:
        # Przepis, który dopiero wejdzie w życie („art79a@po_zmianie”), też jest celem odesłania „art. 79a”.
        parts = row.unit.replace("@po_zmianie", "").split("/")
        for depth in range(1, len(parts) + 1):
            key = "/".join(parts[:depth])
            for owner in (row.document, row.work if row.valid_to is None else None):
                if owner is not None:
                    prefixes.setdefault(owner, set()).add(key)
                    texts.setdefault((owner, key), row.text)
    links, definitions = [], []
    for number, row in enumerate(rows, start=1):
        definitions += [(number, row.work, term, text) for term, text in references.definitions(row.text)]
        if row.kind != "przepis":
            continue  # akty zmieniające odsyłają do zmienianej regulacji, nie do siebie
        for reference in references.extract(row.text, row.unit, row.work):
            if reference.target_work == "inny":
                links.append((number, reference.raw, "inny", reference.target_unit, None, None))
                continue
            owner = reference.target_work or row.document
            target = reference.target_unit
            resolved = target in prefixes.get(owner, set())
            if not resolved and reference.target_work is None:
                # W załączniku „§ 22 ust. 10” zwykle oznacza paragraf samego regulaminu, a nie załącznika.
                owner, target = row.work, re.sub(r"^(?:zal\w*|plik:[^/]+|akt)/", "", target)
                resolved = target in prefixes.get(owner, set())
            suspicious = None
            if resolved and reference.keyword:
                target_text = texts[(owner, target)]
                if not references.keyword_present(reference.keyword, target_text):
                    suspicious = f"w przepisie docelowym nie ma pojęcia „{reference.keyword}”"
            links.append((number, reference.raw, reference.target_work, target, int(resolved), suspicious))
    db.executemany("INSERT INTO refs VALUES (?, ?, ?, ?, ?, ?)", links)
    db.executemany("INSERT INTO definitions VALUES (?, ?, ?, ?)", definitions)


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day else None


# --- odczyt ---


class Store:
    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db = sqlite3.connect(db_path)
        self.db.row_factory = sqlite3.Row

    def state(self, work: str, day: date) -> sqlite3.Row | None:
        return self.db.execute(
            "SELECT * FROM states WHERE work = ? AND start <= ? AND (end IS NULL OR end > ?) AND cycle IS NULL "
            "ORDER BY start DESC LIMIT 1",
            (work, day.isoformat(), day.isoformat()),
        ).fetchone()

    def at(self, work: str, day: date, unit: str = "") -> list[sqlite3.Row]:
        """Przepisy obowiązujące w danym dniu (bez brzmień, które dopiero wejdą w życie)."""
        query = (
            "SELECT * FROM provisions WHERE work = ? AND kind = 'przepis' AND status != 'po_zmianie' AND cycle IS NULL "
            "AND (valid_from IS NULL OR valid_from <= ?) AND (valid_to IS NULL OR valid_to > ?)"
        )
        params: list[Any] = [work, day.isoformat(), day.isoformat()]
        if unit:
            query += " AND (unit = ? OR unit LIKE ?)"
            params += [unit, f"{unit}/%"]
        return self.db.execute(query + " ORDER BY id", params).fetchall()

    def history(self, work: str, unit: str) -> list[sqlite3.Row]:
        return self.db.execute(
            "SELECT * FROM provisions WHERE work = ? AND (unit = ? OR unit = ?) ORDER BY valid_from, id",
            (work, unit, f"{unit}@po_zmianie"),
        ).fetchall()

    def refs(self, provision: int) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM refs WHERE provision = ?", (provision,)).fetchall()

    def counterpart(self, document: str, text: str) -> tuple[sqlite3.Row, float] | None:
        """Przepis z dokumentu najbardziej podobny do `text` — odpowiednik po zmianie numeracji."""
        best: tuple[sqlite3.Row, float] | None = None
        for row in self.db.execute("SELECT * FROM provisions WHERE document = ? AND kind = 'przepis'", (document,)):
            matcher = SequenceMatcher(None, row["text"], text, autojunk=False)
            if best is not None and matcher.quick_ratio() <= best[1]:
                continue
            ratio = matcher.ratio()
            if best is None or ratio > best[1]:
                best = (row, ratio)
        return best


def similarity(first: str, second: str) -> float:
    return SequenceMatcher(None, first, second, autojunk=False).ratio()


@dataclass
class Comparison:
    unchanged: int = 0
    changed: list[str] = field(default_factory=list)
    moved: list[tuple[str, str]] = field(default_factory=list)  # (stary numer, nowy numer)
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)


def compare(old: dict[str, str], new: dict[str, str], same: float = 0.5, moved: float = 0.85) -> Comparison:
    """Porównanie dwóch tekstów ustęp po ustępie (słowniki id → treść), z wykrywaniem zmian numeracji."""
    result = Comparison()
    unmatched_new: list[str] = []
    reused: set[str] = set()  # numery, pod którymi stoi teraz zupełnie inny przepis
    for unit, text in new.items():
        if old.get(unit) == text:
            result.unchanged += 1
        elif unit in old and similarity(old[unit], text) >= same:
            result.changed.append(unit)
        else:
            unmatched_new.append(unit)
            if unit in old:
                reused.add(unit)
    # Dawne przepisy bez odpowiednika pod tym samym numerem: kandydaci na przeniesione albo usunięte.
    candidates = {unit: text for unit, text in old.items() if unit not in new or unit in reused}
    for unit in unmatched_new:
        best, best_ratio = None, moved
        for old_unit, old_text in candidates.items():
            matcher = SequenceMatcher(None, old_text, new[unit], autojunk=False)
            if matcher.quick_ratio() >= best_ratio and (ratio := matcher.ratio()) >= best_ratio:
                best, best_ratio = old_unit, ratio
        if best is not None:
            result.moved.append((best, unit))
            candidates.pop(best)
        else:
            result.added.append(unit)
    result.removed = list(candidates)
    return result
