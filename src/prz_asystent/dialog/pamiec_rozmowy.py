"""Pamięć rozmowy po turze (reports/plan-prawdziwe-ai.md, 3 i 7.1): stan w wersji 2.

| Wynik zawiera | Zapis w stanie |
|---|---|
| Kartę programu z listą semestru | rama z karty; `lists["przedmiot"]` w kolejności tabeli (grupy „egzaminy”, „wspolne”) |
| Jedną kartę przedmiotu | `focus["przedmiot"]`; koordynator — `focus["osoba"]` |
| Kilka kart przedmiotów | `lists["przedmiot"]`, koordynatorzy — `lists["osoba"]` |
| Kartę prowadzących | jedna osoba — `focus["osoba"]`, jej przedmioty — `lists["przedmiot"]`; kilka — `lists["osoba"]` |
| Formularze, cytowane przepisy | `lists["formularz"]`, `lists["przepis"]` |
| Dopytanie | `pending` z opcjami z przycisków |

Rama po turze to zakres pierwszego zadania o danych; encje wszystkich zadań trafiają do pamięci. `history` to dwie
ostatnie wymiany (wiadomość i opis operacji — do bloku kontekstu modelu), `previous` — migawka sprzed tury
(korekta „nie o to mi chodziło” cofa do niej).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from .jezyk import oneline
from .operacje import Wynik, operacja
from .plan import ZadanieU
from .state import HISTORY_LIMIT, LIST_LIMIT, Act, ConversationState, Entity, Frame, Pending, course_key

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


TERMS = {"teraz": "teraz", "zimowy": "zimowy", "letni": "letni", "caly": "wszystkie"}


def act_of(z: ZadanieU, result: Wynik) -> Act:
    """Operacja z argumentami, które pokazał wynik (kolejna tura — „a w roczniku 2026/2027?” — powtarza ją)."""
    courses: list[str] = []
    people: list[str] = []
    cards = result.karty
    if cards.subjects is not None:
        courses = [course_key(item.course.mk, item.course.name, item.program.cycle) for item in cards.subjects.cards]
    elif cards.fee is not None and cards.fee.courses and cards.fee.program is not None:
        courses = [course_key(course.mk, course.name, cards.fee.program.cycle) for course, _ in cards.fee.courses[:4]]
    if not courses:
        courses = [entity.key for entity in z.odwolanie if entity.kind == "przedmiot"]
    if cards.teachers is not None and len(cards.teachers.people) == 1:
        people = [cards.teachers.people[0].full]
    if not people:
        people = [entity.key for entity in z.odwolanie if entity.kind == "osoba"]
    topic = None
    if z.sprawy is not None and getattr(z.sprawy, "trafienia", None):
        topic = z.sprawy.trafienia[0].klucz
    elif z.temat:
        topic = z.temat
    elif z.pytanie:
        topic = z.pytanie
    elif z.aspekt:
        topic = z.aspekt
    return Act(z.co, tuple(courses[:8]), tuple(people[:8]), topic[:200] if topic else None, z.co == "egzaminy",
               TERMS.get(z.okres or ""))


def _remember_program(frame: Frame, lists: dict, focus: dict, card: Any, store: Any) -> Frame:
    """Rama z karty programu; zmiana kierunku czyści pokazane przedmioty, lista semestru to nowe numery."""
    before = frame.programme
    frame = _frame_from_card(frame, card, store)
    if before and before != frame.programme:
        lists.pop("przedmiot", None)
        focus.pop("przedmiot", None)
    if card.semester and card.courses:
        lists["przedmiot"] = _course_entities(card)
    return frame


def _remember_subjects(frame: Frame, lists: dict, focus: dict, subjects: Any) -> Frame:
    """Jeden przedmiot — fokus (z koordynatorem, gdy jeden); kilka — lista z numerami i lista koordynatorów."""
    entities = [Entity("przedmiot", course_key(item.course.mk, item.course.name, item.program.cycle), number, (),
                       item.course.name) for number, item in enumerate(subjects.cards, 1)]
    coordinators = [item.card.coordinator for item in subjects.cards if item.card is not None and item.card.coordinator]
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
    if frame.empty:
        program = subjects.cards[0].program
        frame = frame.with_slots("rozmowa", programme=program.name, level=program.level, form=program.form,
                                 cycle=program.cycle, code=program.code)
    return frame


def _remember_teachers(lists: dict, focus: dict, teachers: Any) -> None:
    people = [Entity("osoba", person.full, number, (), person.full) for number, person in enumerate(teachers.people, 1)]
    if len(people) == 1:
        focus["osoba"] = people[0]
    else:
        lists["osoba"] = tuple(people)
    courses = [Entity("przedmiot", course_key(item.mk, item.name, item.cycle or ""), number, (), item.name)
               for number, item in enumerate(teachers.people[0].courses, 1) if item.mk and item.cycle]
    if courses:
        lists["przedmiot"] = tuple(courses[:LIST_LIMIT])


def _remember_lists(lists: dict, result: Wynik) -> None:
    """Formularze i przepisy z numerami („drugi formularz”, „ten paragraf”)."""
    forms = result.karty.forms
    if forms is not None and forms.forms:
        lists["formularz"] = tuple(Entity("formularz", f"{form.faculty}|{form.title}"[:280], number, (), form.title)
                                   for number, form in enumerate(forms.forms[:12], 1))
    citations = list(getattr(result.odpowiedz, "citations", None) or []) if result.odpowiedz is not None else []
    if citations:
        lists["przepis"] = tuple(Entity("przepis", f"{item.source.hit.entry.work}|{item.source.hit.entry.unit}", number,
                                        (), None) for number, item in enumerate(citations[:12], 1))


def remember_result(state: ConversationState, z: ZadanieU, result: Wynik, store: Any = None) -> ConversationState:
    """Stan po jednym wyniku: rama z karty programu, pokazane encje, ostatnia operacja, dopytanie."""
    lists, focus, frame, cards = dict(state.lists), dict(state.focus), state.frame, result.karty
    if cards.program is not None and result.status != "dopytanie":
        frame = _remember_program(frame, lists, focus, cards.program, store)
    if cards.subjects is not None and cards.subjects.cards:
        frame = _remember_subjects(frame, lists, focus, cards.subjects)
    if cards.teachers is not None and cards.teachers.people:
        _remember_teachers(lists, focus, cards.teachers)
    _remember_lists(lists, result)
    act = act_of(z, result)
    last_act, last_frame_act = state.last_act, state.last_frame_act
    if result.status == "dopytanie":
        asked = result.dopytanie
        response = _Clarified(asked.choices if asked is not None else result.przyciski,
                              asked.reason if asked is not None else "")
        pending = _pending(response, act, _Asked(z.pytanie or z.wzmianka or ""))
    else:
        pending, last_act = None, act
        if operacja(z.co).rama:
            last_frame_act = act
    return replace(state, frame=frame, lists=lists, focus=focus, last_act=last_act, last_frame_act=last_frame_act,
                   pending=pending)


class _Clarified:
    """Dopytanie w kształcie odpowiedzi (`memory._pending` czyta przyciski i powód)."""

    kind = "dopytanie"
    fee = None

    def __init__(self, choices: list[Any], reason: str) -> None:
        self.choices, self.clarify_reason = choices, reason
        self.asked = self.question = ""


class _Asked:
    def __init__(self, text: str) -> None:
        self.text = text


def matter_name(key: str) -> str:
    """Nazwa sprawy formularza bez dopisku w nawiasie („indywidualna organizacja studiów”)."""
    from ..answering.faculty import matters

    name = matters().get(key, {}).get("nazwa", key)
    return name.split(" (", 1)[0]


def summary(z: ZadanieU, result: Wynik) -> str:
    """Opis operacji do bloku „Poprzednio” („kto_prowadzi (Pracownia problemowa II)”, „plan (2. semestr)”)."""
    names: list[str] = []
    cards = result.karty
    if cards.subjects is not None:
        names = [item.course.name for item in cards.subjects.cards[:2]]
    elif cards.teachers is not None and cards.teachers.people:
        names = [person.full for person in cards.teachers.people[:2]]
    elif cards.forms is not None and cards.forms.matters:
        names = [matter_name(key) for key in cards.forms.matters[:2]]
    elif cards.program is not None and cards.program.semester:
        names = [f"{cards.program.semester}. semestr"]
    if result.status == "dopytanie":
        names = ["dopytanie" + (f" o {result.dopytanie.reason}" if result.dopytanie and result.dopytanie.reason
                                else "")]
    elif result.status == "brak":
        names = ["nie znaleziono"]
    if z.rok:
        names.append("rok wcześniej" if z.rok == -1 else f"przesunięcie o {z.rok} r.")
    return z.co + (f" ({'; '.join(names)})" if names else "")


def finish(before: ConversationState, after: ConversationState, message: str, described: str,
           first: tuple[Any, Any] | None = None) -> ConversationState:
    """Stan po całej turze: numer tury, historia, migawka sprzed tury; rama — pierwszego zadania o danych."""
    history = (before.history + ((oneline(message)[:200], described[:120]),))[-HISTORY_LIMIT:]
    state = replace(after, turn=before.turn + 1, history=history, previous=replace(before, previous=None))
    if first is not None:
        subject, frame = first
        if (subject, frame.programme) != (state.subject, state.frame.programme):
            state = replace(state, subject=subject, frame=frame)
    if state.subject != before.subject and not before.frame.empty and (
            state.other_frame is before.other_frame or state.other_frame is None):
        # Zmiana podmiotu rozmowy (z kierunku współlokatora na własne studia albo odwrotnie): poprzednia rama zostaje
        # do powrotu przyciskiem, jak przy akcji „podmiot”.
        state = replace(state, other_frame=before.frame, other_subject=before.subject)
    return state


def merge_lists(state: ConversationState, results: list[Wynik]) -> ConversationState:
    """Prośba łączona (5.2: encje wszystkich zadań trafiają do pamięci): karty przedmiotów kilku zadań to jedna lista
    z numerami, a ich koordynatorzy — lista osób („kiedy ten pierwszy ma konsultacje?”)."""
    cards = [item for result in results if result.karty.subjects is not None for item in result.karty.subjects.cards]
    if sum(1 for result in results if result.karty.subjects is not None) < 2 or len(cards) < 2:
        return state
    lists, focus = dict(state.lists), dict(state.focus)
    lists["przedmiot"] = tuple(Entity("przedmiot", course_key(item.course.mk, item.course.name, item.program.cycle),
                                      number, (), item.course.name) for number, item in enumerate(cards, 1))
    people = list(dict.fromkeys(item.card.coordinator for item in cards if item.card is not None
                                and item.card.coordinator))
    if people:
        lists["osoba"] = tuple(Entity("osoba", full, number, ("koordynatorzy",), full)
                               for number, full in enumerate(people, 1))
    focus.pop("osoba", None)
    focus.pop("przedmiot", None)
    return replace(state, lists=lists, focus=focus)


def act_only(before: ConversationState, act: str, message: str) -> ConversationState:
    """Akt rozmowy bez zadań: korekta cofa do migawki sprzed ostatniej tury, reszta zostawia stan bez zmian."""
    if act == "korekta" and before.previous is not None:
        restored = replace(before.previous, history=before.history, previous=None)
        return finish(before, restored, message, act)
    return finish(before, before, message, act)
