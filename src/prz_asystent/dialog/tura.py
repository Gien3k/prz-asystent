"""Tura rozmowy (reports/plan-prawdziwe-ai.md, 3): przycisk albo wiadomość → zrozumienie → ugruntowanie → wykonanie
operacji z rejestru → pamięć rozmowy. Tekst odpowiedzi składa redakcja.

    akcja przycisku ──────────────────────────────┐
    tekst ─► szybki pas (pamięć szkieletów) ──────┤
       └─► rozumienie (Bielik, 1 wywołanie) ──────┴─► Zrozumienie
    Zrozumienie ─► ugruntowanie ─► zadania ─► operacje (REJESTR) ─► wyniki ─► pamięć rozmowy

Orkiestrator nie rozgałęzia się na nazwach operacji (zasada A7): różnice są w rejestrze. Nowe sformułowanie to
przykład w poleceniu albo wpis w pamięci szkieletów, nigdy nowy warunek na brzmieniu wiadomości (zasada A8).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from . import dwuznacznosc, pamiec_rozmowy, przyklady
from .akcje import tasks_from_action
from .linker import Linker
from .operacje import Wynik, Zasoby, operacja
from .plan import ZadanieU, polacz
from .rozumienie import Zadanie, Zrozumienie, context_block, zrozum
from .state import ConversationState
from .ugruntowanie import Kontekst, after_task, is_mentioned, shown_entities, ugruntuj


@dataclass
class Tura:
    akt: str  # prosba | powitanie | podziekowanie | korekta | o_asystencie | niejasne | niezrozumiale
    rozumiem: str | None
    zadania: list[ZadanieU]
    wyniki: list[Wynik]
    stan: ConversationState
    zrodlo: str  # akcja | pamiec | model | brak
    wywolania: int = 0  # wywołania modelu na zrozumienie tury
    blok: str | None = None  # wiadomość do modelu (do rozumowania i dziennika)
    zrozumienie: Zrozumienie | None = None
    uwagi: list[str] = field(default_factory=list)


def _run(state: ConversationState, tasks: list[Zadanie], kx: Kontekst,
         zasoby: Zasoby) -> tuple[list[ZadanieU], list[Wynik], ConversationState, tuple[Any, Any] | None]:
    """Zadania po kolei: każde ugruntowane na stanie po poprzednim („kto prowadzi X i kiedy ma konsultacje”)."""
    work, grounded, results, first = state, [], [], None
    before = state
    kx.earlier, kx.zadan = {}, len(tasks)
    asked = dwuznacznosc.zapytaj(state, tasks, kx)
    if asked is not None:  # dwie równie dobre interpretacje — rozstrzyga osoba przyciskiem
        z, result = asked
        return [z], [result], after_task(state, z, result, kx.store), None
    for task in tasks:
        z = ugruntuj(task, work, kx)
        merged = polacz(grounded[-1], z) if grounded and operacja(z.co).zbiorcza else None
        if merged is not None:  # operacja zbiorcza: jedno wyliczenie dla przedmiotów obu zadań
            grounded.pop()
            results.pop()
            work, z = before, merged
        before = work
        result = operacja(z.co).wykonaj(z, zasoby)
        result.zadanie = result.zadanie or z
        work = after_task(work, z, result, kx.store)
        kx.earlier = shown_entities(work, result)
        if first is None and operacja(z.co).rodzaj != "prawo":
            first = (work.subject, work.frame)
        grounded.append(z)
        results.append(result)
    return grounded, results, pamiec_rozmowy.merge_lists(work, results), first


def _execute(state: ConversationState, work: ConversationState, grounded: list[ZadanieU], kx: Kontekst,
             zasoby: Zasoby) -> tuple[list[Wynik], ConversationState, tuple[Any, Any] | None]:
    results, first = [], None
    for z in grounded:
        result = operacja(z.co).wykonaj(z, zasoby)
        result.zadanie = result.zadanie or z
        work = after_task(work, z, result, kx.store)
        if first is None and operacja(z.co).rodzaj != "prawo":
            first = (work.subject, work.frame)
        results.append(result)
    return results, work, first


def _empty(result: Wynik) -> bool:
    """Wynik bez treści z danych: nie znaleziono bez powodu i bez najbliższych albo dopytanie o kierunek (pierwsza
    tura bez profilu) — a nie brak z powodem („rok temu nie było Cię jeszcze na tych studiach”)."""
    if result.status == "brak":
        return result.brak is None or not (result.brak.powod or result.brak.najblizsze)
    return result.status == "dopytanie" and result.dopytanie is not None and result.dopytanie.reason == "kierunek"


def _describe(grounded: list[ZadanieU], results: list[Wynik]) -> str:
    return " + ".join(pamiec_rozmowy.summary(z, result) for z, result in zip(grounded, results)) or "—"


def obsluz(state: ConversationState, message: str, action: dict[str, Any] | None, zasoby: Zasoby, linker: Linker,
           llm: Any = None, memory: Any = None) -> Tura:
    """Jedna tura: stan po turze, zadania i wyniki (tekst składa redakcja)."""
    kx = Kontekst(zasoby.store, linker, zasoby.dzien, zasoby.mine, message, pierwsza_tura=state.turn == 0,
                  rocznik=zasoby.rocznik)
    if action:
        grounded, work = tasks_from_action(state, action, kx)
        results, work, first = _execute(state, work, grounded, kx, zasoby)
        after = pamiec_rozmowy.finish(state, work, message, _describe(grounded, results), first)
        return Tura("prosba", None, grounded, results, after, "akcja")
    understood, source, calls, block = None, "brak", 0, None
    if memory is not None:
        understood = memory.znajdz(message, state, linker)
        source = "pamiec" if understood is not None else source
    if understood is None and llm is not None:
        block = context_block(state, kx.profile_frame, zasoby.dzien, list(state.history), message)
        examples = przyklady.render(przyklady.choose(message, state))
        understood, source, calls = zrozum(llm, block, examples), "model", 1
        if memory is not None and getattr(memory, "log", False):
            from .pamiec import log_miss

            log_miss(message, state, linker, understood)
    if understood is None:
        # Zasada A5: bez zrozumienia — pytanie doprecyzowujące z przyciskami, stan bez zmian.
        return Tura("niezrozumiale", None, [], [], state, source, calls, block)
    kx.rozumiem = zasoby.rozumiem = understood.rozumiem
    if understood.akt != "prosba":
        after = pamiec_rozmowy.act_only(state, understood.akt, message)
        return Tura(understood.akt, understood.rozumiem, [], [], after, source, calls, block, understood)
    grounded, results, work, first = _run(state, list(understood.zadania), kx, zasoby)
    notes = []
    data = [result for result in results if operacja(result.co).rodzaj != "prawo"]
    if kx.pierwsza_tura and data and len(data) == len(results) and all(_empty(result) for result in data) \
            and not any(is_mentioned(z) for z in grounded):
        # Pierwsze pytanie bez wzmianki i bez wyniku z danych: droga prawna w brzmieniu osoby (dawna reguła).
        notes.append("Prośba o dane bez wyniku w pierwszej turze — odpowiedź z przepisów.")
        grounded, results, work, first = _run(state, [Zadanie(co="przepisy", pytanie=message)], kx, zasoby)
    after = pamiec_rozmowy.finish(state, work, message, _describe(grounded, results), first)
    return Tura("prosba", understood.rozumiem, grounded, results, after, source, calls, block, understood, notes)
