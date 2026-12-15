"""Typy planu tury (reports/plan-prawdziwe-ai.md, 5.4): zadanie po ugruntowaniu (`ZadanieU`) i założenia, które
odpowiedź nazywa i pozwala zmienić przyciskiem. Wspólne dla ugruntowania, operacji i redakcji.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .linker import Dopasowanie, Pewne, ZakresSzukania
from .state import Entity, Frame, Subject


@dataclass(frozen=True)
class Zalozenie:
    """Przyjęte znaczenie albo wartość (semestr domyślny, rocznik wyliczony, „rok wcześniej” jako poprzednia
    edycja) — nazwane raz w tekście, z przyciskiem zmiany (`akcja`)."""

    slot: str  # semestr | rocznik | znaczenie | wariant
    wartosc: str
    powod: str  # zdanie do tekstu odpowiedzi
    akcja: dict[str, Any] | None = None
    etykieta: str | None = None  # napis przycisku zmiany


@dataclass
class ZadanieU:
    """Zadanie z rozumienia po ugruntowaniu: operacja, rama i podmiot, encje z linkera albo z odwołania, czas."""

    co: str
    rama: Frame = field(default_factory=Frame)
    podmiot: Subject = field(default_factory=Subject)
    zakres: ZakresSzukania | None = None
    przedmioty: Dopasowanie | None = None
    osoby: Dopasowanie | None = None
    sprawy: Dopasowanie | None = None
    aspekt: str | None = None  # zaliczenie | literatura | tresci | wymagania | ects
    temat: str | None = None  # temat treści kształcenia (dosłownie od osoby)
    okres: str | None = None  # teraz | zimowy | letni | caly
    rok: int = 0  # przesunięcie roku akademickiego („w tamtym roku” −1)
    zalozenia: list[Zalozenie] = field(default_factory=list)
    pytanie: str | None = None  # „przepisy”: pytanie dla drogi prawnej
    rocznik: str | None = None  # „przepisy”: rocznik z wiadomości (np. odpowiedź na dopytanie o cykl)
    godziny: int | None = None  # opłata: liczba powtarzanych godzin podana w wiadomości („30 godzin wykładu”)
    brakuje: str | None = None  # wymagany argument bez wzmianki i odwołania → dopytanie (przedmiot | osoba | …)
    odwolanie: list[Entity] = field(default_factory=list)  # encje wskazane numerem z listy
    gdzie: str | None = None  # kierunek zawężający zajęcia osoby („a na mechanice?”)
    gdzie_stopien: str | None = None
    poza: str | None = None  # zajęcia osoby poza tym kierunkiem („a na innych kierunkach?”)
    wydzial: str | None = None  # wydział wskazany w wiadomości (formularze „na WEiI”) — rama rozmowy bez zmian
    brak_czasu: str | None = None  # przesunięcie w czasie poza plan („rok temu nie było Cię jeszcze…”)
    wlasne: bool = False  # rama to studia osoby pytającej z profilu
    pierwsza_tura: bool = False
    wzmianka: str | None = None  # wzmianka argumentu (do tekstu „Nie znalazłem …”)
    ja: bool = False  # „przepisy” w pierwszej osobie w rozmowie o kimś innym — profil osoby pytającej w tej turze
    pozycje: bool = False  # odwołanie porządkowe („ten pierwszy”) — tekst nazywa wskazaną encję


def polacz(first: ZadanieU, second: ZadanieU) -> ZadanieU | None:
    """Dwa zadania tej samej operacji zbiorczej (kalkulator, opłata) w jednej ramie i z pewnymi przedmiotami — jedno
    zadanie z przedmiotami obu („co jeśli nie zdam analiz statystycznych i drzew decyzyjnych?”); inaczej None."""
    if first.co != second.co or first.rama != second.rama or first.podmiot != second.podmiot:
        return None
    if first.odwolanie or second.odwolanie:
        if first.przedmioty is not None or second.przedmioty is not None:
            return None
        return ZadanieU(**{**first.__dict__, "odwolanie": first.odwolanie + second.odwolanie})
    if not (isinstance(first.przedmioty, Pewne) and isinstance(second.przedmioty, Pewne)):
        return None
    hits = first.przedmioty.trafienia + [hit for hit in second.przedmioty.trafienia
                                         if hit not in first.przedmioty.trafienia]
    mention = " i ".join(item for item in (first.wzmianka, second.wzmianka) if item) or None
    return ZadanieU(**{**first.__dict__, "przedmioty": Pewne(hits), "wzmianka": mention,
                       "zalozenia": first.zalozenia + [item for item in second.zalozenia if item not in first.zalozenia]})
