"""Akcje przycisków (reports/plan-prawdziwe-ai.md, 3): przycisk to łatka stanu — od razu zadanie po ugruntowaniu,
bez modelu i bez czytania napisu przycisku.

Akcje (JSON z aplikacji): `sloty` (ustaw: kierunek, wydział, stopień, forma, rocznik, semestr, specjalność; opcjonalnie
`intencja` i `podmiot`), `intencja` (operacja z osobami, przedmiotami, okresem, kierunkiem), `encja` (wybrany przedmiot
albo osoba), `podmiot` (powrót do własnych studiów albo do poprzedniego kierunku). Nazwy operacji jak w rejestrze;
dawne nazwy intencji (`plan_semestru`, `prowadzacy`…) przyjmowane dla zgodności z zapisanymi rozmowami.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from .linker import Pewne, Trafienie
from .operacje import DAWNE, REJESTR, operacja
from .plan import ZadanieU
from .rozumienie import Zadanie
from .state import Act, ConversationState, Entity, Frame, Subject
from .ugruntowanie import Kontekst, _semester, merge, own_frame

SLOT_NAMES = {"kierunek": "programme", "wydzial": "faculty", "stopien": "level", "forma": "form", "rocznik": "cycle",
              "semestr": "semester", "specjalnosc": "speciality"}
ASPECTS = {"zaliczenie": "zaliczenie", "literatura": "literatura", "treści": "tresci", "tresci": "tresci",
           "wymagania": "wymagania"}
PERIODS = {"teraz": "teraz", "zimowy": "zimowy", "letni": "letni", "wszystkie": "caly", "caly": "caly"}


def _name(intent: Any) -> str | None:
    if not isinstance(intent, str):
        return None
    name = DAWNE.get(intent, intent)
    return name if name in REJESTR else None


def _slots(action: dict[str, Any]) -> dict[str, Any]:
    found: dict[str, Any] = {}
    for name, value in (action.get("ustaw") or {}).items():
        slot = SLOT_NAMES.get(name)
        if slot == "semester":
            if isinstance(value, int) and 1 <= value <= 12:
                found[slot] = value
        elif slot and isinstance(value, str) and value:
            found[slot] = value
    return found


def _matter(key: str | None) -> Any:
    from ..answering.faculty import matters

    found = matters().get(key or "")
    if found is None:
        return None
    return Pewne([Trafienie("sprawa", key, found.get("nazwa", key), 1.0, 1.0)])


@dataclass
class _Robocze:
    """Stan roboczy akcji: podmiot, rama, ostatni akt i zapamiętany poprzedni kierunek."""

    subject: Subject
    frame: Frame
    act: Act
    other_frame: Frame | None
    other_subject: Subject | None

    def switch(self, subject: Subject, frame: Frame) -> None:
        self.other_frame, self.other_subject = self.frame, self.subject
        self.subject, self.frame = subject, frame


def _last_frame_act(state: ConversationState) -> Act:
    act = state.last_frame_act or state.last_act or Act("plan")
    return act if _name(act.intent) and operacja(act.intent).rama else Act("plan")


def _subject_action(state: ConversationState, action: dict[str, Any], work: _Robocze, kx: Kontekst) -> None:
    target = action.get("na")
    if target == "self" and kx.profile_frame is not None:
        work.switch(Subject("self"), own_frame(work.frame, kx))
    elif target == "poprzedni" and state.other_frame is not None:
        work.switch(state.other_subject or Subject("programme"), state.other_frame)
    work.act = _last_frame_act(state)


def _entity_act(action: dict[str, Any], act: Act, wanted: str | None) -> Act:
    """Wybrana encja (przedmiot albo osoba) z dopytania: operacja z argumentem tego rodzaju."""
    name = wanted or _name(act.intent)
    kind = action.get("rodzaj")
    if kind not in ("przedmiot", "osoba"):
        return act
    fitting = name if name and operacja(name).argument == kind else None
    if kind == "przedmiot":
        return Act(fitting or "przedmiot", courses=(action["klucz"],), topic=action.get("temat"))
    return Act(fitting or "zajecia_osoby", people=(action["klucz"],), term=act.term)


def _with_lists(action: dict[str, Any], act: Act) -> Act:
    if isinstance(action.get("osoby"), list):
        act = replace(act, people=tuple(str(key) for key in action["osoby"][:4]))
    if isinstance(action.get("przedmioty"), list):
        act = replace(act, courses=tuple(str(key) for key in action["przedmioty"][:8]))
    if action.get("okres"):
        act = replace(act, term=str(action["okres"])[:20])
    return act


def _argument(z: ZadanieU, act: Act, action: dict[str, Any]) -> None:
    """Argument typowany operacji z akcji (aspekt karty, sprawa formularza, temat, miejsce osoby)."""
    argument = operacja(z.co).argument
    if argument == "przedmiot" and act.topic in ASPECTS:
        z.aspekt = ASPECTS[act.topic]
    elif argument == "sprawa":
        z.sprawy = _matter(act.topic)
    elif argument == "temat":
        z.temat = act.topic
    elif argument == "osoba" and isinstance(action.get("gdzie"), str):
        z.gdzie = action["gdzie"]
        z.gdzie_stopien = action.get("stopien") if isinstance(action.get("stopien"), str) else None


def _working(state: ConversationState, action: dict[str, Any]) -> _Robocze:
    act = state.pending.act if state.pending is not None else (state.last_frame_act or state.last_act or Act("plan"))
    work = _Robocze(state.subject, state.frame, act, state.other_frame, state.other_subject)
    target = action.get("podmiot")
    if isinstance(target, dict) and target.get("na") == "other_person":
        work.switch(Subject("other_person", target.get("etykieta"), target.get("rodzaj")), Frame())
    return work


def tasks_from_action(state: ConversationState, action: dict[str, Any],
                      kx: Kontekst) -> tuple[list[ZadanieU], ConversationState]:
    """(zadania, stan roboczy) dla akcji przycisku."""
    kind = action.get("typ")
    work = _working(state, action)
    if kind == "podmiot":
        _subject_action(state, action, work, kx)
    if kind in ("sloty", "intencja") and isinstance(action.get("ustaw"), dict):
        work.frame = merge(work.frame, _slots(action), kx.store, "wybor")
    wanted = _name(action.get("intencja"))
    if wanted and kind != "podmiot":
        base = work.act if _name(work.act.intent) == wanted else Act(wanted)
        work.act = replace(base, intent=wanted, only_exams=wanted == "egzaminy")
    if kind == "encja" and isinstance(action.get("klucz"), str):
        work.act = _entity_act(action, work.act, wanted)
    if kind == "intencja":
        work.act = _with_lists(action, work.act)
    act = work.act
    name = _name(act.intent) or "plan"
    z = ZadanieU(name, work.frame, work.subject, okres=PERIODS.get(act.term or ""), wlasne=work.subject.mode == "self")
    z.odwolanie = [Entity("przedmiot", key, 0, ()) for key in act.courses] + [
        Entity("osoba", key, 0, ()) for key in act.people]
    _argument(z, act, action)
    if operacja(name).semestr:
        z.rama, z.brak_czasu, assumed = _semester(Zadanie(co=name), work.subject, z.rama, kx)
        z.zalozenia += assumed
    result = replace(state, subject=work.subject, frame=z.rama, pending=None, other_frame=work.other_frame,
                     other_subject=work.other_subject)
    return [z], result
