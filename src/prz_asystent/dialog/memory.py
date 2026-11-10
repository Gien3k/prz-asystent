"""Pamięć rozmowy po odpowiedzi (`remember`): rama z pokazanej karty, pokazane encje w kolejności z aplikacji,
ostatnia intencja i dopytanie.

| Odpowiedź zawiera | Zapis w stanie |
|---|---|
| Kartę programu z listą semestru | `lists["przedmiot"]` w kolejności tabeli; grupy „egzaminy”, „wspolne” |
| Jedną kartę przedmiotu | `focus["przedmiot"]` (lista przedmiotów bez zmian); koordynator — `focus["osoba"]` |
| Kilka kart przedmiotów | `lists["przedmiot"]`, koordynatorzy — `lists["osoba"]` |
| Kartę prowadzących | jedna osoba — `focus["osoba"]`; kilka — `lists["osoba"]`; ich przedmioty — `lists["przedmiot"]` |
| Cytowane przepisy, formularze, zagadnienia | `lists["przepis"]`, `lists["formularz"]`, `lists["zagadnienie"]` |
| Dopytanie z przyciskami | `pending` z wariantami |
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from .intents import REGISTRY
from .state import LIST_LIMIT, Act, ConversationState, Entity, Frame, Pending, course_key

SOURCE_ORIGIN = {"pytanie": "pytanie", "profil": "profil", "kalendarz": "wyliczony"}


def shown_courses(card: Any) -> list[Any]:
    """Przedmioty w tabeli karty „Program studiów” (bez wybranej specjalności — tylko wspólne), w kolejności tabeli."""
    plan = getattr(card, "plan", None)
    partial = bool(card.semester and plan is not None and not plan.complete and not card.block)
    return [course for course in card.courses if not partial or not course.block]


def _course_entities(card: Any) -> tuple[Entity, ...]:
    entities: list[Entity] = []
    seen: set[str] = set()
    for course in shown_courses(card):
        key = course_key(course.mk, course.name, card.program.cycle)
        if key in seen:
            continue
        seen.add(key)
        groups = tuple(group for group, wanted in (("egzaminy", course.assessment == "egzamin"),
                                                   ("wspolne", not course.block)) if wanted)
        entities.append(Entity("przedmiot", key, len(entities) + 1, groups, course.name))
    return tuple(entities[:LIST_LIMIT])


def _frame_from_card(frame: Frame, card: Any, store: Any) -> Frame:
    row = card.program
    short = (getattr(store, "faculty_of", {}) or {}).get(row.code) if row.code else None
    slots = {"programme": row.name, "level": row.level, "form": row.form, "cycle": row.cycle, "code": row.code,
             "faculty": short or frame.faculty, "speciality": card.block}
    origins = {slot: frame.origin.get(slot, "rozmowa") if frame.get(slot) == value else "rozmowa"
               for slot, value in slots.items()}
    if card.assumed_cycle:
        origins["cycle"] = "wyliczony"
    if card.semester:
        slots["semester"] = card.semester
        origins["semester"] = (frame.origin.get("semester", "pytanie") if frame.semester == card.semester
                               else SOURCE_ORIGIN.get(card.semester_source or "", "pytanie"))
    return frame.with_slots(origins, **slots)


def remember(state: ConversationState, response: Any, resolution: Any = None, store: Any = None) -> ConversationState:
    """Stan po odpowiedzi."""
    lists = dict(state.lists)
    focus = dict(state.focus)
    frame = state.frame
    act = getattr(resolution, "act", None)
    route = getattr(resolution, "route", None)
    pending = state.pending
    card = getattr(response, "program", None)
    if card is not None and getattr(card, "program", None) is not None and response.kind != "dopytanie":
        before = frame.programme
        frame = _frame_from_card(frame, card, store)
        if before and before != frame.programme:
            lists.pop("przedmiot", None)
            focus.pop("przedmiot", None)
        if card.semester and card.courses:
            lists["przedmiot"] = _course_entities(card)
    subjects = getattr(response, "subjects", None)
    if subjects is not None and subjects.cards:
        entities = [Entity("przedmiot", course_key(item.course.mk, item.course.name, item.program.cycle), number,
                           (), item.course.name) for number, item in enumerate(subjects.cards, 1)]
        coordinators = [item.card.coordinator for item in subjects.cards if item.card is not None
                        and item.card.coordinator]
        if len(entities) == 1:
            focus["przedmiot"] = entities[0]
            if len(set(coordinators)) == 1:
                focus["osoba"] = Entity("osoba", coordinators[0], 1, ("koordynatorzy",), coordinators[0])
        else:
            lists["przedmiot"] = tuple(entities)
            people = list(dict.fromkeys(coordinators))
            if people:
                lists["osoba"] = tuple(Entity("osoba", full, number, ("koordynatorzy",), full)
                                       for number, full in enumerate(people, 1))
                focus.pop("osoba", None)
        if frame.empty and subjects.cards:
            program = subjects.cards[0].program
            frame = frame.with_slots("rozmowa", programme=program.name, level=program.level, form=program.form,
                                     cycle=program.cycle, code=program.code)
    teachers = getattr(response, "teachers", None)
    if teachers is not None and teachers.people:
        people = [Entity("osoba", person.full, number, (), person.full)
                  for number, person in enumerate(teachers.people, 1)]
        if len(people) == 1:
            focus["osoba"] = people[0]
        else:
            lists["osoba"] = tuple(people)
        courses = [Entity("przedmiot", course_key(item.mk, item.name, item.cycle or ""), number, (), item.name)
                   for number, item in enumerate(teachers.people[0].courses, 1) if item.mk and item.cycle]
        if courses:
            lists["przedmiot"] = tuple(courses[:LIST_LIMIT])
    citations = getattr(response, "citations", None) or []
    if citations:
        lists["przepis"] = tuple(Entity("przepis", f"{citation.source.hit.entry.work}|{citation.source.hit.entry.unit}",
                                        number, (), None) for number, citation in enumerate(citations[:12], 1))
    forms = getattr(response, "forms", None)
    if forms is not None and forms.forms:
        lists["formularz"] = tuple(Entity("formularz", f"{form.faculty}|{form.title}"[:280], number, (), form.title)
                                   for number, form in enumerate(forms.forms[:12], 1))
    last_act, last_frame_act = state.last_act, state.last_frame_act
    if response.kind == "dopytanie":
        made = getattr(getattr(resolution, "state", None), "pending", None)
        pending = made if made is not None and route == "dopytanie" else _pending(response, act, resolution)
    else:
        pending = None
        if act is not None and route not in ("rozmowa", "dopytanie") and act.intent != "rozmowa":
            if act.intent == "przepisy":
                last_act = Act("przepisy", topic=(act.topic or getattr(resolution, "text", "") or "")[:200])
            else:
                last_act = _with_shown(act, response)
                if REGISTRY.get(act.intent) is not None and REGISTRY[act.intent].frame_intent:
                    last_frame_act = act
                if act.intent in ("plan_semestru", "egzaminy") and card is None:
                    last_frame_act = act
    return replace(state, frame=frame, lists=lists, focus=focus, last_act=last_act, last_frame_act=last_frame_act,
                   pending=pending)


def _with_shown(act: Act, response: Any) -> Act:
    """Intencja z argumentami, które pokazała odpowiedź (pytanie samodzielne znalazło przedmiot albo osobę po
    nazwie) — kolejna tura („a w roczniku 2026/2027?”, „a w semestrze letnim?”) powtarza ją z tym argumentem."""
    subjects = getattr(response, "subjects", None)
    if not act.courses and act.intent in ("prowadzacy", "przedmiot", "oplata_powtarzanie") and subjects is not None \
            and subjects.cards:
        act = replace(act, courses=tuple(course_key(item.course.mk, item.course.name, item.program.cycle)
                                         for item in subjects.cards))
    fee = getattr(response, "fee", None)
    if not act.courses and act.intent == "oplata_powtarzanie" and fee is not None and fee.courses and fee.program:
        act = replace(act, courses=tuple(course_key(course.mk, course.name, fee.program.cycle)
                                         for course, _ in fee.courses[:4]))
    teachers = getattr(response, "teachers", None)
    if not act.people and act.intent in ("przedmioty_osoby", "konsultacje") and teachers is not None and \
            len(teachers.people) == 1:
        act = replace(act, people=(teachers.people[0].full,))
    return act


def _pending(response: Any, act: Any, resolution: Any) -> Pending | None:
    choices = getattr(response, "choices", None) or []
    intent = act if act is not None and act.intent not in ("rozmowa",) else None
    reason = getattr(response, "clarify_reason", "") or ""
    text = getattr(resolution, "text", None) or getattr(response, "asked", None) or response.question
    if not choices:
        # Dopytanie o rocznik (przepisy zależne od cyklu) albo o braki opłaty za powtarzanie.
        kind = "oplata_powtarzanie" if getattr(response, "fee", None) is not None else "przepisy"
        return Pending(Act(kind), ("rocznik",), (), (text or "")[:400])
    options: list[Entity] = []
    missing: set[str] = set()
    for number, choice in enumerate(choices, 1):
        action = getattr(choice, "action", None) or {}
        if action.get("typ") == "encja":
            options.append(Entity(action.get("rodzaj", "przedmiot"), action.get("klucz", ""), number, (), choice.label))
            missing.add(action.get("rodzaj", "przedmiot"))
        elif action.get("typ") == "sloty":
            for name in (action.get("ustaw") or {}):
                missing.add({"wydzial": "wariant", "stopien": "wariant", "forma": "forma", "semestr": "semestr",
                             "specjalnosc": "specjalnosc", "rocznik": "rocznik"}.get(name, name))
            options.append(Entity("wariant", choice.label[:110], number, (), choice.label))
    if reason == "intencja" or intent is None:
        return Pending(Act("rozmowa"), tuple(sorted(missing)) or ("intencja",), tuple(options))
    return Pending(intent, tuple(sorted(missing)) or ("wariant",), tuple(options), (text or "")[:400])
