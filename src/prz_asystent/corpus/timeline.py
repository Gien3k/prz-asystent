"""Oś czasu dzieła: zdarzenia (akty i ich terminy) i dokument z pełnym brzmieniem obowiązującym od każdego z nich.

Wspólna dla raportu kontrolnego (corpus/report.py) i bazy wersji (versions/).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from .inventory import Document

_TEXT_ROLES = {"tekst", "tekst_jednolity", "tekst_ujednolicony"}


@dataclass
class Event:
    start: date
    document: Document  # akt albo samodzielny tekst, od którego zaczyna się nowy stan
    reverts: bool = False  # koniec przepisu czasowego: wraca poprzednie brzmienie
    text: Document | None = None  # dokument z pełnym brzmieniem obowiązującym od `start`
    text_kind: str = ""  # skąd tekst: rola dokumentu, „akt_bazowy” albo „w_akcie” (do wyodrębnienia z aktu)


def start_of(document: Document) -> date | None:
    """Od kiedy stosuje się brzmienie wprowadzone dokumentem."""
    return document.applies_from or document.effective_from


def parent_act(document: Document, docs: list[Document]) -> Document | None:
    """Akt, do którego dokument jest załącznikiem (ten sam numer aktu)."""
    if not document.act_number:
        return None
    return next(
        (d for d in docs if d is not document and d.act_number == document.act_number
         and d.role in {"akt_bazowy", "zmiana"}),
        None,
    )


def events(docs: list[Document]) -> list[Event]:
    """Zdarzenia posortowane według daty, z przypisanym dokumentem pełnego brzmienia (jeśli jest)."""
    found: list[Event] = []
    for document in docs:
        start = start_of(document)
        if document.role in {"akt_bazowy", "zmiana"} and start:
            found.append(Event(start, document))
            if document.effective_until:
                found.append(Event(document.effective_until + timedelta(days=1), document, reverts=True))
        elif document.role in _TEXT_ROLES and (
            # Tekst ujednolicony ma numer aktu bazowego, ale to osobna migawka (stan na dzień).
            document.role == "tekst_ujednolicony" or not parent_act(document, docs)
        ):
            if start := document.label_valid_from or document.act_date:
                found.append(Event(start, document))
    for event in found:
        event.text, event.text_kind = _text_for(event, docs)
    # Akty wchodzące w życie tego samego dnia — w kolejności ich wydania: późniejszy akt może zmieniać brzmienie nadane
    # przez wcześniejszy (Dz.U. 2022 poz. 682 skreśla wyraz dodany przez poz. 583, oba z mocą od 24.02.2022).
    return sorted(found, key=lambda event: (event.start, event.document.act_date or date.min))


def _text_for(event: Event, docs: list[Document]) -> tuple[Document | None, str]:
    document = event.document
    if document.role in _TEXT_ROLES:
        return document, document.role
    if event.reverts:
        return None, ""
    for candidate in docs:
        if candidate.role in {"tekst", "tekst_jednolity"} and (
            parent_act(candidate, docs) is document
            or (candidate.role == "tekst_jednolity" and candidate.label_valid_from == event.start)
        ):
            return candidate, candidate.role
    if document.role == "akt_bazowy" and document.path:
        # Bez osobnego pliku z tekstem regulacją jest sam akt (np. krótkie zarządzenie 81/2021 o opłatach).
        return document, "akt_bazowy"
    if document.mentions_consolidated:
        return None, "w_akcie"
    return None, ""
