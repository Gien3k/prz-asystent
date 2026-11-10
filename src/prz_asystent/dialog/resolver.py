"""Resolver kontekstu: `resolve_turn_intent_and_state` — zrozumienie tury przed wyborem drogi odpowiedzi.

Kolejność: przycisk (łatka stanu, bez czytania tekstu) → odpowiedź na dopytanie → podmiot (S1–S7, wariant ostrożny
z decyzji 2: do profilu USOS wraca tylko wyraźny zwrot albo przycisk) → rama (delta: tura zmienia tylko sloty, które
wymienia) → intencja (z wiadomości, a bez niej — powtórzenie ostatniej) → wiązanie odwołań do pokazanych encji →
model tylko wtedy, gdy kod nie rozumie całej wiadomości (zasada pokrycia), pilnowany przez kod.

Resolver nie czyta tekstu sam: wszystko, co wie o wiadomości, ma z leksykonu (`Mentions`) albo z delty modelu.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any

from ..answering.clarify import Choice, Clarification
from ..programs.match import Studies, studies as resolve_studies
from . import lexicon, render
from .intents import REGISTRY, argument_of, reading_for, route_of, spec
from .lexicon import Mentions, Reading, Reference
from .state import Act, ConversationState, Entity, Frame, Pending, Subject, find_course, frame_of

Interpreter = Callable[..., Any]  # (stan, wiadomość, profil, historia) → TurnDelta | None


@dataclass
class Transition:
    """Zmiana względem poprzedniej tury (do nawiązania w tekście odpowiedzi)."""

    subject_changed: bool = False
    returned_self: bool = False
    new_frame: bool = False  # pierwszy kierunek w rozmowie albo zmiana kierunku
    changed: dict[str, tuple[Any, Any]] = field(default_factory=dict)  # slot → (było, jest)
    intent_changed: bool = False
    reference: Entity | None = None  # związana encja z odwołania („ten pierwszy”)
    inherited: bool = False  # intencja powtórzona z poprzedniej tury


@dataclass
class Resolution:
    state: ConversationState  # stan po zrozumieniu tury (przed zapamiętaniem odpowiedzi)
    act: Act
    reading: Reading
    route: str  # dane | narzedzie | przepisy | dopytanie | rozmowa
    via: str  # akcja | leksykon | model | awaryjnie
    question: str  # wiadomość osoby (albo napis przycisku)
    text: str  # pytanie dla kart szukających po słowach i dla drogi prawnej
    studies: Studies | None = None
    transition: Transition = field(default_factory=Transition)
    turn_profile: Any = None  # profil użyty w tej turze; None przy cudzych studiach
    missing: list[str] = field(default_factory=list)
    assumed: dict[str, str] = field(default_factory=dict)  # slot → powód (domyslny | wyliczony)
    llm_calls: int = 0
    clarification: Clarification | None = None
    parts: list["Resolution"] = field(default_factory=list)  # pytanie łączone (kilka intencji w jednej wiadomości)
    courses: list[Any] | None = None  # przedmioty wskazane odwołaniem albo przyciskiem (CourseRow)
    people: list[tuple[str, str, str]] | None = None  # osoby wskazane odwołaniem albo przyciskiem
    where: str | None = None  # kierunek zawężający zajęcia osoby („czy prowadzi na mechanice?”)
    cohort: str | None = None  # rocznik podany w tej turze (pytanie, wybór w aplikacji)
    fresh: bool = False  # pytanie samodzielne: karty jak dla pytania bez rozmowy
    mentions: Mentions | None = None
    problems: list[str] = field(default_factory=list)

    @property
    def asked(self) -> str:
        """Pytanie, na które odpowiada asystent (do historii i opisu „rozumiane jako”)."""
        return self.text


# --- pomocnicze

def profile_studies(profile: Any, store: Any, cohort: str | None = None) -> Studies | None:
    """Studia osoby pytającej z profilu USOS rozwiązane w magazynie (nazwa z KRK, kod, wydział)."""
    if profile is None or not getattr(profile, "wlaczony", False):
        return None
    mine = profile.studies()
    return resolve_studies("", store, mine, cohort or profile.cycle)


def initial_state(profile: Any, store: Any, cohort: str | None = None) -> ConversationState:
    mine = profile_studies(profile, store, cohort)
    if mine is not None and mine.name:
        return ConversationState(subject=Subject("self"), frame=frame_of(mine, "profil"))
    return ConversationState()


def _people_rows(store: Any, keys: tuple[str, ...] | list[str]) -> list[tuple[str, str, str]]:
    known = {full: (first, last, full) for first, last, full in store.people()} if hasattr(store, "people") else {}
    return [known[key] for key in keys if key in known]


def _courses_of(store: Any, keys: tuple[str, ...], frame: Frame | None) -> list[Any]:
    found = []
    for key in keys:
        if (pair := find_course(store, key, frame)) is not None:
            found.append(pair[1])
    return found


def _row(store: Any, frame: Frame) -> Any:
    return lexicon._frame_row(store, frame)


def _semesters(store: Any, frame: Frame) -> int | None:
    row = _row(store, frame)
    return (row.plan_semesters or row.semesters) if row is not None else None


# --- podmiot rozmowy (tabela 4.4; reguła S5 wyłączona — decyzja 2, wariant ostrożny)

def decide_subject(state: ConversationState, mentions: Mentions, mine: Studies | None) -> tuple[Subject, str]:
    current = state.subject
    if (person := mentions.value("inna_osoba")) is not None:
        label, gender = person
        return Subject("other_person", label, gender), "S2"
    if mentions.has("ja", "strong") and mine is not None:
        return Subject("self"), "S3"
    name = mentions.value("kierunek")
    if name and name != state.frame.programme:
        if mine is not None and mine.name and mentions.found.name == mine.name and \
                (mentions.found.level in (None, mine.level)):
            return Subject("self"), "S4"
        if current.mode == "other_person" and not state.frame.programme:
            return current, "S2"  # kierunek tej samej osoby („współlokator” w poprzedniej turze, kierunek teraz)
        return Subject("programme"), "S4"
    if mentions.reading.other and current.mode == "self":
        return Subject("other_person"), "S2"
    if state.frame.empty and current.mode == "self" and mine is None:
        return Subject("programme" if name else "self"), "S7"
    return current, "S7"


# --- rama (tabela 4.5)

def _text_slots(mentions: Mentions, cohort: str | None) -> dict[str, Any]:
    found = mentions.found
    slots: dict[str, Any] = {}
    if found.name:
        slots["programme"] = found.name
    if level := (mentions.value("stopien") or found.level):
        slots["level"] = level
    if found.form:
        slots["form"] = found.form
    if found.faculty:
        slots["faculty"] = found.faculty
    if found.block:
        slots["speciality"] = found.block
    if cycle := (mentions.value("rocznik") or cohort):
        slots["cycle"] = cycle
    return slots


def merge_frame(frame: Frame, slots: dict[str, Any], store: Any, origin: str = "pytanie") -> Frame:
    """Delta: zmienione sloty i to, co od nich zależy; reszta zostaje (pochodzenie „rozmowa”)."""
    new = frame.carried()
    if "programme" in slots and slots["programme"] != frame.programme:
        rows = store.find(slots["programme"]) if hasattr(store, "find") else []
        keep: dict[str, Any] = {}
        if frame.level and any(row.level == frame.level for row in rows) and "level" not in slots:
            keep["level"] = frame.level
        if frame.form and any(row.form == frame.form for row in rows) and "form" not in slots:
            keep["form"] = frame.form
        if frame.cycle and frame.origin.get("cycle") != "wyliczony" and "cycle" not in slots:
            keep["cycle"] = frame.cycle
        if frame.semester and "semester" not in slots and any(
                (row.plan_semesters or row.semesters or 0) >= frame.semester for row in rows):
            keep["semester"] = frame.semester
        new = Frame().with_slots({slot: frame.origin.get(slot, "rozmowa") for slot in keep}, **keep).carried()
        new = new.with_slots(origin, programme=slots["programme"])
    for slot in ("faculty", "level", "form", "cycle", "speciality", "code"):
        if slot in slots and slots[slot] != new.get(slot):
            new = new.with_slots(origin, **{slot: slots[slot]})
            if slot in ("level", "faculty"):
                new = new.with_slots(origin, speciality=slots.get("speciality"), code=None)
                if new.origin.get("cycle") == "wyliczony":
                    new = new.with_slots(origin, cycle=None)
            if slot == "faculty" and "code" not in slots:
                new = new.with_slots(origin, code=None)
    if "semester" in slots and slots["semester"] != new.semester:
        new = new.with_slots(slots.get("semester_origin", origin), semester=slots["semester"])
        if new.origin.get("cycle") == "wyliczony":
            new = new.with_slots(origin, cycle=None)  # rocznik na tym semestrze liczy się od nowa
    if new.semester and new.programme and "semester" not in slots:
        limit = _semesters(store, new)
        if limit and new.semester > limit:
            new = new.with_slots(origin, semester=None)
    return new


def _semester_slot(mentions: Mentions, base: Frame) -> dict[str, Any]:
    value = mentions.value("semestr")
    if value is None:
        return {}
    kind, number = value
    if kind == "abs":
        return {"semester": number}
    if kind == "rel" and base.semester:
        target = base.semester + number
        return {"semester": target} if 1 <= target <= 12 else {}
    if kind == "current":
        return {"semester": None, "current": True}
    return {}


# --- intencja

_LEMMA_ORDER = ("konsultacje", "przedmioty_osoby", "zaliczenie", "literatura", "kalkulator", "egzaminy", "formularz",
                "zagadnienia", "program", "prowadzacy", "plan_semestru", "przepisy")
_LEMMA_INTENT = {"zaliczenie": "przedmiot", "literatura": "przedmiot", "kalkulator": "kalkulator_niezdania",
                 "zagadnienia": "zagadnienia_dyplomowe"}


def _lemma_intent(mentions: Mentions, refs: list[Reference]) -> str | None:
    found = set(mentions.intents)
    for name in _LEMMA_ORDER:
        if name not in found:
            continue
        if name == "plan_semestru" and refs:
            continue  # „ten pierwszy przedmiot” — odwołanie, nie lista zajęć
        if name == "prowadzacy" and "konsultacje" in found:
            continue
        return _LEMMA_INTENT.get(name, name)
    return None


def _topic(mentions: Mentions) -> str | None:
    if "zaliczenie" in mentions.intents:
        return "zaliczenie"
    if "literatura" in mentions.intents:
        return "literatura"
    sections = mentions.reading.subject_intents
    return sections[0] if len(sections) == 1 else None


# --- odwołania (tabela 4.6)

@dataclass
class Binding:
    entities: list[Entity] = field(default_factory=list)
    ambiguous: bool = False
    candidates: list[Entity] = field(default_factory=list)
    reason: str = ""


def bind_references(state: ConversationState, refs: list[Reference], kind: str, last_group: str | None) -> Binding:
    items = list(state.lists.get(kind, ()))
    for reference in refs:
        if reference.kind == "pronoun":
            if kind in state.focus:
                return Binding([state.focus[kind]])
            if len(items) == 1:
                return Binding(items)
            return Binding(ambiguous=True, candidates=items[:8], reason="brak")
        group = reference.group
        pool = items
        if group and group not in ("przedmiot", "osoba", "formularz"):
            pool = [entity for entity in items if group in entity.groups]
        elif last_group and kind == "przedmiot":
            grouped = [entity for entity in items if last_group in entity.groups]
            number = reference.number or 1
            # Pozycja w grupie wyliczonej w ostatniej odpowiedzi (egzaminy), a poza nią — w całej liście.
            pool = grouped if grouped and (number == -1 or number <= len(grouped)) else items
        if not pool:
            return Binding(ambiguous=True, candidates=items[:8], reason="pusta")
        if reference.kind == "count":
            count = reference.count or 1
            if reference.exact and len(pool) != count:
                return Binding(ambiguous=True, candidates=pool[:8], reason="liczba")
            start = 0 if (reference.number or 1) in (1, -1) else (reference.number or 1) - 1
            chosen = pool[start:start + count] if reference.number != -1 else pool[-count:]
            if len(chosen) < count:
                return Binding(ambiguous=True, candidates=pool[:8], reason="poza")
            return Binding(chosen)
        number = reference.number or 1
        index = len(pool) - 1 if number == -1 else number - 1
        if not 0 <= index < len(pool):
            return Binding(ambiguous=True, candidates=pool[:8], reason="poza")
        return Binding([pool[index]])
    return Binding()


def _reference_clarification(binding: Binding, intent: str, kind: str) -> Clarification:
    what = "przedmiot" if kind == "przedmiot" else "osobę"
    if binding.reason == "poza" and binding.candidates:
        text = f"Na pokazanej liście nie ma takiej pozycji. O który {what if kind == 'przedmiot' else 'z nich'} chodzi?"
    elif binding.candidates:
        text = f"Nie wiem, o {'który przedmiot' if kind == 'przedmiot' else 'którą osobę'} chodzi. Wybierz:"
    else:
        text = (f"Nie wiem, o {'który przedmiot' if kind == 'przedmiot' else 'którą osobę'} chodzi — w tej rozmowie "
                f"nie pokazałem jeszcze takiej listy. Napisz nazwę {'przedmiotu' if kind == 'przedmiot' else 'osoby'}.")
    choices = [Choice(f"„{entity.label}”" if entity.label else entity.key, entity.label or entity.key,
                      {"typ": "encja", "rodzaj": kind, "klucz": entity.key, "intencja": intent})
               for entity in binding.candidates[:8]]
    return Clarification(text, choices, "odwolanie")


# --- główna funkcja

def resolve_turn_intent_and_state(state: ConversationState | None, utterance: str, action: dict | None,
                                  profile: Any, day: date, store: Any, interpret: Interpreter | None = None, *,
                                  cohort: str | None = None, history: list | None = None,
                                  chosen: bool = False) -> Resolution:
    """Zrozumienie tury: stan po turze, intencja z argumentami, droga odpowiedzi i to, czego brakuje."""
    profile = profile if profile is not None and getattr(profile, "wlaczony", False) else None
    state = state if state is not None and not (state.empty and profile is not None) else \
        initial_state(profile, store, cohort)
    mine = profile_studies(profile, store, cohort)
    if action:
        return _from_action(state, action, utterance, profile, mine, day, store)
    clauses = lexicon.split_clauses(utterance) if not chosen else [utterance]
    if len(clauses) > 1:
        # Kolejne zdania tej samej wiadomości to już rozmowa („… i z czego mam egzaminy?” — kontynuacja ramy).
        parts = [_resolve(state if index == 0 else replace(state, turn=max(state.turn, 1)), clause, profile, mine,
                          day, store, interpret, cohort, history, chosen)
                 for index, clause in enumerate(clauses)]
        data = [part for part in parts if part.route in ("dane", "narzedzie")]
        intents = {part.act.intent for part in parts}
        if data and len(intents) > 1 and all(part.route in ("dane", "narzedzie", "przepisy") for part in parts):
            main = data[-1]
            composite = replace(main, parts=parts, question=utterance, route="laczone",
                                llm_calls=sum(part.llm_calls for part in parts))
            return composite
    return _resolve(state, utterance, profile, mine, day, store, interpret, cohort, history, chosen)


def _resolve(state: ConversationState, text: str, profile: Any, mine: Studies | None, day: date, store: Any,
             interpret: Interpreter | None, cohort: str | None, history: list | None, chosen: bool) -> Resolution:
    mentions = lexicon.scan(text, store, state, profile, day)
    reading = mentions.reading
    # 1. Odpowiedź na dopytanie.
    if state.pending is not None and (filled := _answer_pending(state, mentions, text, profile, mine, day, store,
                                                                cohort)) is not None:
        return filled
    # 2. Grzecznościowe zakończenie: stan bez zmian.
    if mentions.small_talk and reading.intent() is None:
        return Resolution(replace(state, turn=state.turn + 1), Act("rozmowa"), reading, "rozmowa", "leksykon", text,
                          text, mentions=mentions)

    subject, rule = decide_subject(state, mentions, mine)
    previous = state.frame
    transition = Transition()
    other_frame, other_subject = state.other_frame, state.other_subject
    returned = subject.mode == "self" and state.subject.mode != "self"
    switched = subject != state.subject and not (subject.mode == state.subject.mode == "other_person"
                                                 and subject.label in (None, state.subject.label))
    slots = _text_slots(mentions, cohort)
    strong_self = mentions.has("ja", "strong") and mine is not None and mine.name and subject.mode == "self"
    if strong_self and not switched and previous != frame_of(mine, "profil"):
        base = frame_of(mine, "profil")
        if previous.semester and previous.origin.get("semester") in ("pytanie", "wybor", "rozmowa"):
            limit = _semesters(store, base)
            if limit is None or previous.semester <= limit:
                base = base.with_slots("rozmowa", semester=previous.semester)
    elif switched:
        other_frame, other_subject = previous, state.subject
        transition.subject_changed = True
        if subject.mode == "self":
            base = frame_of(mine, "profil") if mine is not None and mine.name else Frame()
            # Semestr zostaje z rozmowy, jeśli podała go osoba pytająca i istnieje w jej programie.
            if previous.semester and previous.origin.get("semester") in ("pytanie", "wybor", "rozmowa"):
                limit = _semesters(store, base) if not base.empty else None
                if limit is None or previous.semester <= limit:
                    base = base.with_slots("rozmowa", semester=previous.semester)
            transition.returned_self = returned
        else:
            base = Frame()  # inna osoba albo inny kierunek: tylko sloty z wiadomości
            if rule == "S4" and subject.mode == "programme" and state.subject.mode != "self":
                base = previous  # kierunek zmieniony w rozmowie o kierunku: delta
    else:
        base = previous
    semester = _semester_slot(mentions, base if not base.empty else previous)
    current_semester = semester.pop("current", False)
    frame = merge_frame(base, {**slots, **semester}, store)
    if current_semester and subject.mode == "self":
        frame = frame.with_slots("profil", semester=mine.semester if mine is not None else None)
    transition.changed = {slot: values for slot, values in previous.diff(frame).items() if slot != "code"}
    transition.new_frame = frame.programme != previous.programme and bool(frame.programme)

    # 3. Intencja.
    refs = [item.value for item in mentions.all("odwolanie")]
    if state.turn == 0:
        refs = [ref for ref in refs if ref.kind != "pronoun"]  # pierwsza tura: nic jeszcze nie pokazano
    full = reading.intent()
    named = _named_courses(text, frame, state, store) if frame.programme else []
    intent = full
    # Lematy intencji z leksykonu (krótkie kontynuacje: „a egzaminy?”, „kiedy ma konsultacje?”) tylko w trwającej
    # rozmowie; pierwsze pytanie rozpoznają wzorce kart jak dotąd.
    talking = state.turn > 0
    if talking and "konsultacje" in mentions.intents and not named and intent in ("prowadzacy", "przedmiot", None):
        intent = "konsultacje"  # konsultacje osoby z rozmowy (albo nazwanej), nie karta przedmiotu
    if intent == "program" and reading.course_list and not reading.listing and subject.mode != "self" and \
            "caly_program" not in mentions.intents:
        intent = "plan_semestru"  # „jakie zajęcia ma współlokator…” — plan semestru (domyślnie 1.), nie metryczka
    semester_named = (mentions.value("semestr") or (None,))[0] == "abs"
    if intent == "program" and semester_named and not reading.listing_count:
        intent = "plan_semestru"  # „plan studiów logistyka licencjat 2 semestr” — lista zajęć tego semestru
    pronouns_only = not any(ref.kind != "pronoun" for ref in refs)
    if intent == "prowadzacy" and "kto" not in mentions.intents and state.last_act is not None and \
            state.last_act.intent in ("przedmioty_osoby", "konsultacje") and not named and pronouns_only:
        intent = "przedmioty_osoby"  # „to tylko tyle, nie prowadzi nic więcej?” — dalej o tej osobie
    exam_only = "egzaminy" in mentions.intents and not named and not any(ref.kind != "pronoun" for ref in refs)
    if talking and (lexicon.exam_follow(text) or (exam_only and full in ("przedmiot", None)
                                                  and mentions.length <= 7)):
        intent = "egzaminy"
    if intent in ("przedmiot", "prowadzacy") and not named and not refs and frame.programme and not reading.course \
            and not reading.who_teaches:
        intent = None
    if intent is None and talking:
        intent = _lemma_intent(mentions, refs)
        if intent == "prowadzacy" and "kto" not in mentions.intents and state.last_act is not None and \
                state.last_act.intent in ("przedmioty_osoby", "konsultacje") and not named and pronouns_only:
            intent = "przedmioty_osoby"
        if intent in ("plan_semestru",) and not (semester or slots or switched or current_semester) and \
                state.last_frame_act is not None and full is None and mentions.residue:
            intent = None
    inherited = False
    if intent in ("plan_semestru", "egzaminy") and frame.empty and not mentions.found.name and \
            state.last_act is not None and state.last_act.intent == "przepisy":
        intent, inherited = "przepisy", True  # „chodzi o 2 semestr” po pytaniu o przepisy — doprecyzowanie
    person_act = state.last_act is not None and state.last_act.intent in ("przedmioty_osoby", "konsultacje")
    term = lexicon.term_in(text)
    if intent is None and refs and state.last_act is not None:
        intent, inherited = state.last_act.intent, True
    if intent is None and named and state.last_act is not None and argument_of(state.last_act.intent) == "przedmiot":
        intent, inherited = state.last_act.intent, True  # „a systemy operacyjne?” — to samo o innym przedmiocie
    if intent is None and person_act and "zakres_osoby" in mentions.intents:
        intent, inherited = state.last_act.intent, True  # „a na innych kierunkach?” — ta sama osoba, inny zakres
    if intent is None and talking and state.last_act is not None and state.last_act.intent in ("formularz", "tresci") \
            and mentions.length <= 8 and not mentions.found.name and not semester:
        intent = state.last_act.intent  # „a o indywidualną organizację studiów?” — ta sama sprawa, nowy temat
    frame_change = bool(set(transition.changed) & {"programme", "level", "form", "cycle"}) or (
        bool(semester) and not current_semester)
    triggered = transition.changed or switched or semester or slots or mentions.has("ja", "strong") or (
        term and person_act)
    if intent is None and triggered and (state.last_frame_act is not None or state.last_act is not None):
        if transition.subject_changed and person_act and subject.mode == "other_person":
            return _intent_choice(state, subject, frame, mentions, text, profile, store)
        if person_act and not frame_change and not switched:
            last = state.last_act
        else:
            last = state.last_frame_act or state.last_act
        intent, inherited = last.intent, True
    transition.inherited = inherited

    # 4. Argumenty.
    if refs and argument_of(intent) is None and state.lists.get("przedmiot") and \
            any(ref.kind in ("ordinal", "count") for ref in refs) and intent not in ("przepisy", "rozmowa"):
        intent = "przedmiot"  # „a ten dwudziesty?” po liście semestru — pozycja z listy, nie znów plan
    kind = argument_of(intent)
    binding = Binding()
    last_group = "egzaminy" if state.last_act is not None and (state.last_act.intent == "egzaminy"
                                                                 or state.last_act.only_exams) else None
    if kind is not None and refs:
        binding = bind_references(state, refs, kind, last_group)
    act = Act(intent) if intent else Act("przepisy")
    courses: list[Any] | None = None
    people: list[tuple[str, str, str]] | None = None
    if kind == "przedmiot":
        if binding.entities:
            courses = _courses_of(store, tuple(entity.key for entity in binding.entities), frame)
        elif named and inherited:
            courses = named  # „a systemy operacyjne?” — przedmiot z programu ramy
        elif named:
            courses = None  # nazwa w wiadomości: karta znajdzie przedmiot po słowach
        elif inherited and state.last_act is not None and state.last_act.courses:
            courses = _courses_of(store, state.last_act.courses, frame)
        elif not reading.course or not mentions.residue:
            focus = state.focus.get("przedmiot")
            if focus is not None and not named and (inherited or not reading.course or not _has_name(mentions)):
                courses = _courses_of(store, (focus.key,), frame)
        if courses:
            act = replace(act, courses=tuple(_course_keys(courses, frame, store)))
    elif kind == "osoba":
        if binding.entities:
            people = _people_rows(store, [entity.key for entity in binding.entities])
        elif not lexicon.named_people(text, store)[1]:
            if inherited and state.last_act is not None and state.last_act.people:
                people = _people_rows(store, state.last_act.people)
            elif "osoba" in state.focus:
                people = _people_rows(store, [state.focus["osoba"].key])
        if people:
            act = replace(act, people=tuple(full for _, _, full in people))
        if term is None and inherited and state.last_act is not None:
            term = state.last_act.term if not (lexicon.term_in(text) or mentions.has("kierunek")) else None
        act = replace(act, term=term)
    if act.intent == "oplata_powtarzanie" and courses and len(courses) > 1:
        act = replace(act, intent="kalkulator_niezdania")  # „ile zapłacę, jak nie zdam tych dwóch?” — kalkulator
    if intent == "przedmiot":
        act = replace(act, topic=_topic(mentions) or (state.last_act.topic if inherited and state.last_act else None))
    if intent in ("egzaminy",):
        act = replace(act, only_exams=True)
    if intent in ("formularz", "tresci"):
        act = replace(act, topic=lexicon.topic_in(text))
    # Nawiązanie „Pierwszy na liście to …” tylko przy odwołaniu porządkowym albo liczbie (nie przy zaimku).
    ordinal = any(ref.kind in ("ordinal", "count") for ref in refs)
    transition.reference = binding.entities[0] if binding.entities and ordinal else None
    transition.intent_changed = state.last_act is None or state.last_act.intent != act.intent

    # Kontynuacja pytania o przepisy: pełne brzmienie pisze model (kod zna tylko poprzednie pytanie i ramę).
    # Odwołanie poza listą albo bez listy przy zrozumianej wiadomości: dopytanie z przyciskami, bez modelu.
    # Intencja z argumentem bez argumentu („przedmioty na 3 semie” — samo słowo, bez nazwy przedmiotu) to brak
    # pewności: model rozstrzyga, czy to lista zajęć, czy przedmiot.
    unbound = kind == "przedmiot" and courses is None and not named and not refs and not mentions.residue
    certain = not mentions.residue and intent is not None and not (
        inherited and intent == "przepisy") and not unbound
    via = "leksykon" if certain else "awaryjnie"
    calls = 0
    delta = None
    if not certain and interpret is not None and not chosen:
        calls = 1
        try:
            delta = interpret(state, text, profile, history)
        except Exception:  # noqa: BLE001 — błąd modelu: wynik z leksykonu na zachowanym stanie (Z4)
            delta = None
        if delta is not None:
            from .interpret import apply_delta

            applied = apply_delta(delta, mentions, state, subject, frame, act, store, mine)
            if applied is not None:
                subject, frame, act, extra = applied
                intent = act.intent
                via = "model"
                if extra.get("courses") is not None:
                    courses = extra["courses"]
                if extra.get("people") is not None:
                    people = extra["people"]
                # Pierwsza tura: pytanie o przepisy zostaje w brzmieniu osoby (jak dotąd); pełne brzmienie od modelu
                # tylko przy nawiązaniu do rozmowy.
                text_for_legal = (extra.get("standalone") or None) if state.turn > 0 else None
                if text_for_legal and _periods_only(text_for_legal, text, day):
                    text_for_legal = None  # model zmienił tylko porównywane okresy — zostaje brzmienie osoby
                transition.changed = {slot: values for slot, values in previous.diff(frame).items()
                                      if slot != "code"}
                transition.new_frame = frame.programme != previous.programme and bool(frame.programme)
                if subject != state.subject and not transition.subject_changed:
                    transition.subject_changed = True
                    other_frame, other_subject = previous, state.subject
                    transition.returned_self = subject.mode == "self"
                binding = Binding(binding.entities)
                return _finish(state, subject, frame, act, mentions, text, profile, mine, store, transition, via, calls,
                               courses, people, other_frame, other_subject, cohort, binding, history,
                               standalone=text_for_legal)
    if binding.ambiguous and kind is not None:
        clar = _reference_clarification(binding, act.intent, kind)
        new_state = replace(state, turn=state.turn + 1, subject=subject, frame=frame,
                            pending=Pending(act, (kind,), tuple(binding.candidates)))
        return Resolution(new_state, act, reading, "dopytanie", via, text, text, transition=transition,
                          clarification=clar, llm_calls=calls, mentions=mentions)
    return _finish(state, subject, frame, act, mentions, text, profile, mine, store, transition, via, calls, courses,
                   people, other_frame, other_subject, cohort, binding, history)


def _periods_only(rewritten: str, text: str, day: date) -> bool:
    """Pytanie samodzielne od modelu zmienia okresy, które osoba nazwała sama („w 2024 i 2025 roku” → „2024/2025
    w porównaniu do 2023/2024”), a nie dodaje treści z rozmowy — zostaje brzmienie osoby (okresy z jej słów)."""
    from ..answering.question import adds_topic

    own = lexicon.comparison(text, day)
    return bool(own) and lexicon.comparison(rewritten, day) != own and not adds_topic(rewritten, text)


def _has_name(mentions: Mentions) -> bool:
    return bool(mentions.residue)


def _named_courses(text: str, frame: Frame, state: ConversationState, store: Any) -> list[Any]:
    listed = lexicon.listed_by_name(text, state.lists.get("przedmiot", ()))
    if listed:
        return _courses_of(store, tuple(entity.key for entity in listed), frame)
    row = _row(store, frame)
    return lexicon.named_courses(text, row, frame.speciality, row.name) if row is not None else []


def _course_keys(courses: list[Any], frame: Frame, store: Any) -> list[str]:
    from .state import course_key

    row = _row(store, frame)
    cycle = row.cycle if row is not None else frame.cycle or ""
    return [course_key(course.mk, course.name, cycle) for course in courses]


def _finish(state: ConversationState, subject: Subject, frame: Frame, act: Act, mentions: Mentions, text: str,
            profile: Any, mine: Studies | None, store: Any, transition: Transition, via: str, calls: int,
            courses: list[Any] | None, people: list[tuple[str, str, str]] | None, other_frame: Frame | None,
            other_subject: Subject | None, cohort: str | None, binding: Binding, history: list | None,
            standalone: str | None = None) -> Resolution:
    reading = mentions.reading
    intent = act.intent
    route = "przepisy" if intent == "przepisy" else route_of(intent)
    assumed: dict[str, str] = {}
    # Wartości domyślne (5.1, decyzja 1): semestr przy cudzych studiach — 1. semestr z przełącznikiem.
    needs_semester = intent in ("plan_semestru", "egzaminy")
    if needs_semester and subject.mode != "self" and frame.programme and not frame.semester:
        frame = frame.with_slots("domyslny", semester=1)
    if needs_semester and subject.mode != "self" and frame.origin.get("semester") == "domyslny":
        assumed["semester"] = "domyslny"  # nazwany w tekście („Nie wiem, na którym semestrze…”) z przełącznikiem
    new_state = replace(state, turn=state.turn + 1, subject=subject, frame=frame, pending=None,
                        other_frame=other_frame, other_subject=other_subject)
    # Profil osoby pytającej: wyłączony przy innej osobie (reguła S6: pytanie o przepisy w 1. osobie — w tej turze).
    turn_profile = profile if subject.mode != "other_person" else None
    if route == "przepisy" and subject.mode == "other_person" and mentions.has("ja") and profile is not None:
        turn_profile = profile
    own_intent = reading.intent() is not None
    same_as_profile = mine is not None and frame.programme == mine.name and frame.level == mine.level and         frame.form == mine.form and frame.cycle == mine.cycle
    # Pytanie samodzielne: karty jak dla pytania bez rozmowy (te same wzorce i dopasowania co dotąd).
    worded = bool([name for name in mentions.intents if name not in ("kto", "przepisy")]) or reading.fee or \
        reading.topics or reading.tool is not None or reading.download or reading.listing
    fresh = route == "przepisy" or (state.turn == 0 and act.intent == (reading.intent() or act.intent)) or worded and (
        own_intent and courses is None and people is None and not transition.inherited and intent != "egzaminy"
        or (own_intent and intent == "egzaminy" and reading.semester_list)) and (
        bool(mentions.found.name) or (subject.mode == "self" and same_as_profile))
    if act.intent in ("formularz", "tresci") and act.topic and act.topic != text:
        fresh = False  # sprawa albo temat od modelu („urlop zdrowotny”) — karta szuka po nich, nie po całym zdaniu
    if courses is not None or people is not None or transition.inherited or (
            route != "przepisy" and act.intent != reading.intent() and not (
                act.intent == "egzaminy" and reading.semester_list)):
        fresh = route == "przepisy"
    if fresh:
        question = standalone or (_legal_question(state, text, mentions, frame, subject) if route == "przepisy"
                                  else text)
        if route == "przepisy":
            # Kontynuacja pytania o przepisy: zostaje pytanie, do którego nawiązuje (bez zagnieżdżania nawiązań).
            followed = not standalone and question != text and state.last_act is not None and \
                state.last_act.intent == "przepisy" and state.last_act.topic
            act = Act("przepisy", topic=(state.last_act.topic if followed else question)[:200])
        reading_used = reading
        own = profile.studies() if subject.mode == "self" and profile is not None else None
        cycle = cohort or (profile.cycle if profile is not None and subject.mode != "other_person" else None)
        studies_used = resolve_studies(question if route == "przepisy" else text, store, own, cycle)
        if route == "przepisy" and not studies_used.name and not frame.empty:
            studies_used = frame.to_studies(mine if subject.mode == "self" else None)
    else:
        question = render.canonical(act, frame, subject, courses, people, text)
        reading_used = reading_for(act, question, frame.semester)
        reading_used.text = text if intent not in ("formularz", "tresci") else reading_used.text
        studies_used = frame.to_studies(mine if subject.mode == "self" else None)
        if not reading_used.semester and needs_semester and frame.semester:
            reading_used.semester = frame.semester
        if needs_semester and subject.mode == "self" and frame.origin.get("semester") == "profil" and                 not mentions.has("semestr"):
            reading_used.semester = None  # bieżący semestr osoby: jak w pytaniu „co mam w tym semestrze”
    # Rocznik z treści pytania o przepisy rozpoznaje analiza pytania (rok akademicki to nie zawsze cykl kształcenia).
    turn_cohort = cohort if route == "przepisy" else (cohort or mentions.value("rocznik"))
    return Resolution(new_state, act, reading_used, route, via, mentions.text, question, studies_used, transition,
                      turn_profile, [], assumed, calls, None, [], courses, people, None, turn_cohort, fresh, mentions)


def mine_raw(profile: Any) -> Studies | None:
    return profile.studies() if profile is not None else None


def _legal_question(state: ConversationState, text: str, mentions: Mentions, frame: Frame, subject: Subject) -> str:
    """Pytanie o przepisy w rozmowie bez modelu: kontynuacja pytania o przepisy („a na drugim semestrze jak to
    wyglądało?”) — z poprzednim pytaniem i ramą; pytanie samodzielne — bez zmian."""
    last = state.last_act
    own = mentions.reading.intent() is not None or (len(mentions.residue) >= 2 and not mentions.text.lower()
                                                    .lstrip(" „\"").startswith(("a ", "i ", "to ")))
    if last is not None and last.intent == "przepisy" and last.topic and not own:
        return render.legal_followup(last.topic, text, frame, subject)
    return text


def _intent_choice(state: ConversationState, subject: Subject, frame: Frame, mentions: Mentions, text: str,
                   profile: Any, store: Any) -> Resolution:
    """Po pytaniu o prowadzącego krótka kontynuacja z inną osobą i kierunkiem („a u mojego współlokatora na
    mechanice?”): dwie interpretacje do wyboru (akcje, bez doklejania tekstu)."""
    teacher = state.last_act.people[0] if state.last_act and state.last_act.people else None
    programme = frame.programme
    where = f"na kierunku {programme}" if programme else "na kierunku tej osoby"
    who = render.who(subject)
    level = frame.level
    first = Choice(f"Czy {teacher or 'ta osoba'} prowadzi zajęcia {where}?", f"Czy {teacher} prowadzi zajęcia {where}?",
                   {"typ": "intencja", "intencja": "przedmioty_osoby", "osoby": [teacher] if teacher else [],
                    "gdzie": programme, "stopien": level})
    slots = {key: value for key, value in (("kierunek", programme), ("stopien", level), ("wydzial", frame.faculty))
             if value}
    second = Choice(f"Plan zajęć: {who} {where}", f"Plan zajęć: {who} {where}",
                    {"typ": "sloty", "ustaw": slots, "intencja": "plan_semestru",
                     "podmiot": {"na": "other_person", "etykieta": subject.label, "rodzaj": subject.gender}})
    clar = Clarification("Pytanie można zrozumieć na dwa sposoby — wybierz, o który chodzi:", [first, second],
                         "intencja")
    new_state = replace(state, turn=state.turn + 1)
    return Resolution(new_state, Act("rozmowa"), mentions.reading, "dopytanie", "leksykon", text, text,
                      clarification=clar, mentions=mentions)


# --- odpowiedź na dopytanie

def _answer_pending(state: ConversationState, mentions: Mentions, text: str, profile: Any, mine: Studies | None,
                    day: date, store: Any, cohort: str | None) -> Resolution | None:
    pending = state.pending
    act = pending.act
    reading = mentions.reading
    own = reading.intent()
    if act.intent in ("przepisy", "oplata_powtarzanie") and pending.question:
        # Odpowiedź na pytanie o rocznik (i inne braki opłaty): uzupełnia poprzednie pytanie.
        found = mentions.value("rocznik") or cohort or _cohort_of(text, day)
        if own is not None and own != act.intent and not found:
            return None
        extra = lexicon.without_cycle(text)
        joined = render.joined(pending.question, text) if (extra or not found) else pending.question
        joined_mentions = lexicon.scan(joined, store, replace(state, pending=None), profile, day)
        subject = state.subject
        studies_used = resolve_studies(joined, store, mine_raw(profile) if subject.mode == "self" else None,
                                       found or (profile.cycle if profile is not None and subject.mode == "self"
                                                 else None))
        frame = state.frame
        if studies_used.name and studies_used.name != frame.programme:
            frame = merge_frame(Frame() if subject.mode != "self" else frame, _text_slots(joined_mentions, found),
                                store, "pytanie")
        new_state = replace(state, turn=state.turn + 1, pending=None, frame=frame)
        route = "przepisy" if act.intent == "przepisy" else "dane"
        return Resolution(new_state, replace(act, topic=joined[:200]), joined_mentions.reading, route, "leksykon",
                          text, joined, studies_used, Transition(), profile if subject.mode == "self" else None,
                          cohort=found, fresh=True, mentions=joined_mentions)
    missing = set(pending.missing)
    slots: dict[str, Any] = {}
    if missing & {"wariant", "stopien", "wydzial", "forma"}:
        for slot in ("level", "faculty", "form"):
            value = getattr(mentions.found, slot) or (mentions.value("stopien") if slot == "level" else None)
            if value:
                slots[slot] = value
    if "semestr" in missing and (value := mentions.value("semestr")) is not None and value[0] == "abs":
        slots["semester"] = value[1]
    if "rocznik" in missing and (value := mentions.value("rocznik")):
        slots["cycle"] = value
    chosen: list[Entity] = []
    refs = [item.value for item in mentions.all("odwolanie")]
    if missing & {"przedmiot", "osoba"} and pending.options:
        if refs and refs[0].kind == "ordinal" and refs[0].number:
            index = len(pending.options) - 1 if refs[0].number == -1 else refs[0].number - 1
            if 0 <= index < len(pending.options):
                chosen = [pending.options[index]]
        if not chosen:
            chosen = lexicon.listed_by_name(text, pending.options)[:1]
    if not slots and not chosen:
        return None
    if own is not None and own != act.intent and not slots:
        return None
    if mentions.found.name and mentions.found.name != state.frame.programme:
        return None  # inny kierunek — nowe pytanie
    frame = merge_frame(state.frame, slots, store, "wybor") if slots else state.frame
    new_state = replace(state, pending=None)
    if chosen:
        kind = chosen[0].kind
        if kind == "przedmiot":
            act = replace(act, courses=tuple(entity.key for entity in chosen))
        elif kind == "osoba":
            act = replace(act, people=tuple(entity.key for entity in chosen))
    return _from_act(new_state, act, frame, state.subject, text, profile, mine, store, via="leksykon",
                     mentions=mentions)


def _cohort_of(text: str, day: date) -> str | None:
    from ..answering.question import cohort_of

    return cohort_of(text, day)


# --- przyciski (akcje)

def _from_action(state: ConversationState, action: dict, label: str, profile: Any, mine: Studies | None, day: date,
                 store: Any) -> Resolution:
    kind = action.get("typ")
    subject = state.subject
    frame = state.frame
    act = state.pending.act if state.pending is not None else (state.last_frame_act or state.last_act or
                                                               Act("plan_semestru"))
    other_frame, other_subject = state.other_frame, state.other_subject
    transition = Transition()
    where = None
    if isinstance(action.get("podmiot"), dict):
        target = action["podmiot"]
        if target.get("na") == "other_person":
            other_frame, other_subject = frame, subject
            subject = Subject("other_person", target.get("etykieta"), target.get("rodzaj"))
            frame = Frame()
            transition.subject_changed = True
    if kind == "podmiot":
        target = action.get("na")
        if target == "self" and mine is not None:
            other_frame, other_subject = frame, subject
            base = frame_of(mine, "profil")
            if frame.semester and frame.origin.get("semester") in ("pytanie", "wybor", "rozmowa"):
                limit = _semesters(store, base)
                if limit is None or frame.semester <= limit:
                    base = base.with_slots("rozmowa", semester=frame.semester)
            subject, frame = Subject("self"), base
            transition.subject_changed = transition.returned_self = True
        elif target == "poprzedni" and state.other_frame is not None:
            other_frame, other_subject = frame, subject
            subject, frame = state.other_subject or Subject("programme"), state.other_frame
            transition.subject_changed = True
            transition.returned_self = subject.mode == "self"
        act = state.last_frame_act or state.last_act or Act("plan_semestru")
        if act.intent not in REGISTRY or not REGISTRY[act.intent].frame_intent:
            act = Act("plan_semestru")
    if kind in ("sloty", "intencja") and isinstance(action.get("ustaw"), dict):
        slots = {}
        for name, value in action["ustaw"].items():
            slot = {"kierunek": "programme", "wydzial": "faculty", "stopien": "level", "forma": "form",
                    "rocznik": "cycle", "semestr": "semester", "specjalnosc": "speciality"}.get(name)
            if slot == "semester":
                if isinstance(value, int) and 1 <= value <= 12:
                    slots[slot] = value
            elif slot and isinstance(value, str) and value:
                slots[slot] = value
        before = frame
        frame = merge_frame(frame, slots, store, "wybor")
        transition.changed = {slot: values for slot, values in before.diff(frame).items() if slot != "code"}
        transition.new_frame = frame.programme != before.programme and bool(frame.programme)
    if isinstance(action.get("intencja"), str) and action["intencja"] in REGISTRY:
        wanted = action["intencja"]
        if kind != "podmiot":
            base = act if act.intent == wanted else Act(wanted)
            act = replace(base, intent=wanted, only_exams=wanted == "egzaminy")
    if kind == "intencja" and act.intent == "plan_semestru":
        act = replace(act, only_exams=False)
    if kind == "encja" and isinstance(action.get("klucz"), str):
        entity_kind = action.get("rodzaj")
        wanted = action.get("intencja") if action.get("intencja") in REGISTRY else act.intent
        if entity_kind == "przedmiot":
            act = Act(wanted or "przedmiot", courses=(action["klucz"],), topic=action.get("temat"))
        elif entity_kind == "osoba":
            act = Act(wanted or "przedmioty_osoby", people=(action["klucz"],), term=act.term)
    if kind == "intencja" and isinstance(action.get("osoby"), list):
        act = replace(act, people=tuple(str(key) for key in action["osoby"][:4]))
        if action.get("okres"):
            act = replace(act, term=str(action["okres"])[:20])
        where = action.get("gdzie") if isinstance(action.get("gdzie"), str) else None
    if kind == "intencja" and isinstance(action.get("przedmioty"), list):
        act = replace(act, courses=tuple(str(key) for key in action["przedmioty"][:8]))
    if kind == "intencja" and action.get("okres") and not action.get("osoby"):
        act = replace(act, term=str(action["okres"])[:20])
    state = replace(state, pending=None, other_frame=other_frame, other_subject=other_subject)
    result = _from_act(state, act, frame, subject, label, profile, mine, store, via="akcja", transition=transition)
    result.where = where
    if where and isinstance(action.get("stopien"), str):
        result.assumed["where_level"] = action["stopien"]
    return result


def _from_act(state: ConversationState, act: Act, frame: Frame, subject: Subject, label: str, profile: Any,
              mine: Studies | None, store: Any, via: str, transition: Transition | None = None,
              mentions: Mentions | None = None) -> Resolution:
    """Intencja ze stanu (przycisk, odpowiedź na dopytanie): flagi potoku z intencji, studia z ramy."""
    transition = transition or Transition()
    transition.inherited = True
    if not transition.changed:
        transition.changed = {slot: values for slot, values in state.frame.diff(frame).items() if slot != "code"}
    assumed: dict[str, str] = {}
    if act.intent in ("plan_semestru", "egzaminy") and subject.mode != "self" and frame.programme and not frame.semester:
        frame = frame.with_slots("domyslny", semester=1)
    if act.intent in ("plan_semestru", "egzaminy") and subject.mode != "self" and             frame.origin.get("semester") == "domyslny":
        assumed["semester"] = "domyslny"
    courses = _courses_of(store, act.courses, frame) if act.courses else None
    people = _people_rows(store, act.people) if act.people else None
    question = render.canonical(act, frame, subject, courses, people, label)
    reading = reading_for(act, question, frame.semester)
    reading.text = label if act.intent not in ("formularz", "tresci") else reading.text
    turn_profile = profile if subject.mode == "self" else None
    studies_used = frame.to_studies(mine if subject.mode == "self" else None)
    new_state = replace(state, turn=state.turn + 1, subject=subject, frame=frame, pending=None)
    return Resolution(new_state, act, reading, route_of(act.intent), via, label, question, studies_used, transition,
                      turn_profile, [], assumed, 0, None, [], courses, people, None, frame.cycle
                      if frame.origin.get("cycle") in ("pytanie", "wybor") else None, False,
                      mentions or Mentions(label, (), (), reading))


__all__ = ["Binding", "Resolution", "Transition", "bind_references", "decide_subject", "initial_state", "merge_frame",
           "profile_studies", "resolve_turn_intent_and_state"]
