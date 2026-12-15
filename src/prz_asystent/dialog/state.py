"""Stan rozmowy: podmiot, rama studiów (sloty z pochodzeniem), pokazane encje, ostatnia intencja, dopytanie.

Stan wędruje do aplikacji (`stan` w odpowiedzi) i wraca z kolejnym pytaniem. Niesie tylko klucze: `rehydrate`
sprawdza każdy w magazynie studiów, usuwa nieznane i odtwarza nazwy po stronie serwera — nazwy przysłane przez
klienta są ignorowane, więc do modelu nie trafia tekst spoza magazynu (poza pytaniem osoby, które i tak pisze ona).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any, Literal

from ..programs.match import Studies

STATE_VERSION = 2
VERSIONS = (1, 2)  # wersja 1 (przed planem prawdziwe-ai) — bez historii i migawki
HISTORY_LIMIT = 2  # wymian w bloku kontekstu dla modelu („Poprzednio: …”)
HISTORY_TEXT = 200
Origin = Literal["pytanie", "wybor", "profil", "rozmowa", "domyslny", "wyliczony"]
SLOTS = ("programme", "code", "faculty", "level", "form", "cycle", "semester", "speciality")
SLOT_NAMES = {"programme": "kierunek", "code": "kod", "faculty": "wydzial", "level": "stopien", "form": "forma",
              "cycle": "rocznik", "semester": "semestr", "speciality": "specjalnosc"}
SLOT_KEYS = {name: slot for slot, name in SLOT_NAMES.items()}
LEVELS = ("pierwszego stopnia", "drugiego stopnia", "jednolite magisterskie", "szkoła doktorska")
FORMS = ("stacjonarne", "niestacjonarne")
ENTITY_KINDS = ("przedmiot", "osoba", "przepis", "wariant", "formularz", "zagadnienie", "specjalnosc")
LIST_LIMIT = 60  # encji na listę
TEXT_LIMIT = 400  # pytanie zapamiętane przy dopytaniu


@dataclass(frozen=True)
class Subject:
    """Podmiot rozmowy (`subject_mode`): osoba pytająca, inna osoba albo kierunek bez osoby."""

    mode: Literal["self", "other_person", "programme"] = "self"
    label: str | None = None  # lemat z leksykonu: „współlokator”, „koleżanka”, „brat”
    gender: Literal["m", "f"] | None = None


@dataclass(frozen=True)
class Frame:
    """Rama studiów (`active_filter`): sloty i skąd jest każda wartość."""

    programme: str | None = None  # nazwa kierunku z magazynu
    code: str | None = None  # kod kierunku w KRK („FDP”) — rozstrzyga wydział
    faculty: str | None = None  # skrót wydziału
    level: str | None = None
    form: str | None = None
    cycle: str | None = None  # „2025/2026”
    semester: int | None = None
    speciality: str | None = None  # identyfikator bloku (S)
    origin: dict[str, str] = field(default_factory=dict, compare=False)

    @property
    def empty(self) -> bool:
        return not self.programme

    def get(self, slot: str) -> Any:
        return getattr(self, slot)

    def with_slots(self, origin: str | dict[str, str], **slots: Any) -> "Frame":
        """Nowa rama z podanymi slotami; `origin` — jedno pochodzenie dla wszystkich albo słownik slot → pochodzenie."""
        changed = {slot: value for slot, value in slots.items() if slot in SLOTS}
        origins = dict(self.origin)
        for slot, value in changed.items():
            if value is None:
                origins.pop(slot, None)
            else:
                origins[slot] = origin if isinstance(origin, str) else origin.get(slot, "rozmowa")
        return replace(self, **changed, origin=origins)

    def carried(self) -> "Frame":
        """Ta sama rama w kolejnej turze: wartości z pytania i wyboru dostają pochodzenie „rozmowa”."""
        return replace(self, origin={slot: ("rozmowa" if origin in ("pytanie", "wybor") else origin)
                                     for slot, origin in self.origin.items()})

    def diff(self, other: "Frame") -> dict[str, tuple[Any, Any]]:
        return {slot: (self.get(slot), other.get(slot)) for slot in SLOTS if self.get(slot) != other.get(slot)}

    def to_studies(self, mine: Studies | None = None) -> Studies:
        """Most do istniejących kart: studia z ramy. `mine` — studia z profilu (rozwiązane w magazynie): gdy rama
        to kierunek z profilu, karty dostają też jego id USOS, początek studiów i specjalność."""
        if mine is not None and mine.name and self.programme == mine.name and self.level == mine.level \
                and self.form == mine.form:
            same_cycle = self.cycle == mine.cycle
            return replace(mine, cycle=self.cycle or mine.cycle, block=self.speciality,
                           semester=mine.semester if same_cycle else None,
                           start=mine.start if same_cycle else None, from_profile=True)
        return Studies(name=self.programme, level=self.level, form=self.form, cycle=self.cycle,
                       faculty=self.faculty, code=self.code, block=self.speciality, from_profile=False)


def frame_of(found: Studies, origin: str) -> Frame:
    """Rama ze studiów rozwiązanych w magazynie (profil albo pytanie)."""
    slots = {"programme": found.name, "code": found.code, "faculty": found.faculty, "level": found.level,
             "form": found.form, "cycle": found.cycle, "semester": found.semester, "speciality": found.block}
    return Frame().with_slots(origin, **{slot: value for slot, value in slots.items() if value is not None})


@dataclass(frozen=True)
class Entity:
    kind: str  # przedmiot | osoba | przepis | wariant | formularz | zagadnienie | specjalnosc
    key: str  # przedmiot: „mk|cykl”; osoba: pełny zapis z tabeli prowadzacy; przepis: „dzieło|jednostka”
    position: int  # numer na liście pokazanej osobie (od 1), zgodny z kolejnością w aplikacji
    groups: tuple[str, ...] = ()  # („egzaminy”,), („wspolne”,), („koordynatorzy”,)
    label: str | None = field(default=None, compare=False)  # tylko po stronie serwera (rehydrate, odpowiedź)


@dataclass(frozen=True)
class Act:
    intent: str  # nazwy jak w router.Kind + „rozmowa”, „przepisy”
    courses: tuple[str, ...] = ()  # klucze encji „przedmiot”
    people: tuple[str, ...] = ()  # klucze encji „osoba”
    topic: str | None = None  # sprawa formularza, temat treści kształcenia
    only_exams: bool = False
    term: str | None = None  # teraz | zimowy | letni | wszystkie — zakres zajęć osoby


@dataclass(frozen=True)
class Pending:
    """Asystent czeka na odpowiedź na dopytanie."""

    act: Act
    missing: tuple[str, ...]  # („wariant”,), („przedmiot”,), („rocznik”,)
    options: tuple[Entity, ...] = ()
    question: str | None = None  # pytanie, które dopytanie uzupełnia (droga prawna i opłaty)


@dataclass(frozen=True)
class ConversationState:
    version: int = STATE_VERSION
    turn: int = 0
    subject: Subject = Subject()
    frame: Frame = Frame()
    lists: dict[str, tuple[Entity, ...]] = field(default_factory=dict)
    focus: dict[str, Entity] = field(default_factory=dict)
    last_act: Act | None = None
    last_frame_act: Act | None = None
    pending: Pending | None = None
    other_frame: Frame | None = None
    other_subject: Subject | None = None
    history: tuple[tuple[str, str], ...] = ()  # (wiadomość osoby, opis operacji) — dwie ostatnie wymiany
    previous: "ConversationState | None" = field(default=None, compare=False)  # migawka sprzed ostatniej tury

    @property
    def empty(self) -> bool:
        return self.turn == 0 and self.frame.empty and self.last_act is None


# --- serializacja (klucze polskie, jak reszta API)

def _act_json(act: Act | None) -> dict[str, Any] | None:
    if act is None:
        return None
    data: dict[str, Any] = {"intencja": act.intent}
    if act.courses:
        data["przedmioty"] = list(act.courses)
    if act.people:
        data["osoby"] = list(act.people)
    if act.topic:
        data["temat"] = act.topic
    if act.only_exams:
        data["egzaminy"] = True
    if act.term:
        data["okres"] = act.term
    return data


def _entity_json(entity: Entity) -> dict[str, Any]:
    data: dict[str, Any] = {"rodzaj": entity.kind, "klucz": entity.key, "pozycja": entity.position}
    if entity.groups:
        data["grupy"] = list(entity.groups)
    if entity.label:
        data["nazwa"] = entity.label  # do pokazania; przy powrocie ignorowana (rehydrate)
    return data


def _frame_json(frame: Frame | None) -> dict[str, Any] | None:
    if frame is None:
        return None
    data = {SLOT_NAMES[slot]: frame.get(slot) for slot in SLOTS if frame.get(slot) is not None}
    if frame.origin:
        data["pochodzenie"] = {SLOT_NAMES[slot]: origin for slot, origin in frame.origin.items()}
    return data


def _subject_json(subject: Subject | None) -> dict[str, Any] | None:
    if subject is None:
        return None
    return {key: value for key, value in (("tryb", subject.mode), ("etykieta", subject.label),
                                          ("rodzaj", subject.gender)) if value is not None}


def to_json(state: ConversationState) -> dict[str, Any]:
    data: dict[str, Any] = {"wersja": state.version, "tura": state.turn, "podmiot": _subject_json(state.subject),
                            "rama": _frame_json(state.frame)}
    if state.lists:
        data["listy"] = {kind: [_entity_json(entity) for entity in items] for kind, items in state.lists.items()}
    if state.focus:
        data["fokus"] = {kind: _entity_json(entity) for kind, entity in state.focus.items()}
    for name, act in (("ostatnia", state.last_act), ("ostatnia_rama", state.last_frame_act)):
        if act is not None:
            data[name] = _act_json(act)
    if state.pending is not None:
        data["dopytanie"] = {"akt": _act_json(state.pending.act), "brakuje": list(state.pending.missing),
                             "opcje": [_entity_json(entity) for entity in state.pending.options]}
        if state.pending.question:
            data["dopytanie"]["pytanie"] = state.pending.question
    if state.other_frame is not None:
        data["inna_rama"] = _frame_json(state.other_frame)
        data["inny_podmiot"] = _subject_json(state.other_subject)
    if state.history:
        data["historia"] = [[question, summary] for question, summary in state.history]
    if state.previous is not None:
        data["poprzedni"] = to_json(replace(state.previous, previous=None))
    return data


def _text(value: Any, limit: int = 200) -> str | None:
    return value.strip()[:limit] if isinstance(value, str) and value.strip() else None


def _act_from(data: Any) -> Act | None:
    if not isinstance(data, dict) or not isinstance(data.get("intencja"), str):
        return None
    return Act(data["intencja"][:40], tuple(str(key)[:200] for key in data.get("przedmioty") or [] if key)[:8],
               tuple(str(key)[:200] for key in data.get("osoby") or [] if key)[:8], _text(data.get("temat")),
               bool(data.get("egzaminy")), _text(data.get("okres"), 20))


def _entity_from(data: Any, position: int | None = None) -> Entity | None:
    if not isinstance(data, dict) or data.get("rodzaj") not in ENTITY_KINDS or not isinstance(data.get("klucz"), str):
        return None
    number = data.get("pozycja")
    return Entity(data["rodzaj"], data["klucz"][:300], int(number) if isinstance(number, int) else (position or 0),
                  tuple(str(group)[:30] for group in data.get("grupy") or [])[:4])


def _frame_from(data: Any) -> Frame | None:
    if not isinstance(data, dict):
        return None
    slots: dict[str, Any] = {}
    for name, slot in SLOT_KEYS.items():
        value = data.get(name)
        if slot == "semester":
            slots[slot] = value if isinstance(value, int) and 1 <= value <= 12 else None
        else:
            slots[slot] = _text(value, 160)
    origins = data.get("pochodzenie") if isinstance(data.get("pochodzenie"), dict) else {}
    origin = {SLOT_KEYS[name]: str(value) for name, value in origins.items() if name in SLOT_KEYS
              and value in ("pytanie", "wybor", "profil", "rozmowa", "domyslny", "wyliczony")}
    frame = Frame(**slots)
    return replace(frame, origin={slot: origin.get(slot, "rozmowa") for slot in SLOTS if frame.get(slot) is not None})


def _subject_from(data: Any) -> Subject | None:
    if not isinstance(data, dict) or data.get("tryb") not in ("self", "other_person", "programme"):
        return None
    gender = data.get("rodzaj") if data.get("rodzaj") in ("m", "f") else None
    return Subject(data["tryb"], _text(data.get("etykieta"), 40), gender)


def _lists_from(data: Any) -> dict[str, tuple[Entity, ...]]:
    lists = {}
    for kind, items in (data or {}).items():
        if kind in ENTITY_KINDS and isinstance(items, list):
            found = [entity for number, item in enumerate(items[:LIST_LIMIT], 1)
                     if (entity := _entity_from(item, number)) is not None and entity.kind == kind]
            if found:
                lists[kind] = tuple(found)
    return lists


def _pending_from(raw: Any) -> Pending | None:
    if not isinstance(raw, dict) or (act := _act_from(raw.get("akt"))) is None:
        return None
    return Pending(act, tuple(str(item)[:30] for item in raw.get("brakuje") or [])[:6],
                   tuple(entity for item in (raw.get("opcje") or [])[:12] if (entity := _entity_from(item)) is not None),
                   _text(raw.get("pytanie"), TEXT_LIMIT))


def _history_from(data: Any) -> tuple[tuple[str, str], ...]:
    return tuple((_text(item[0], HISTORY_TEXT) or "", _text(item[1], 120) or "")
                 for item in (data or [])[-HISTORY_LIMIT:]
                 if isinstance(item, list) and len(item) == 2 and isinstance(item[0], str))


def from_json(data: Any) -> ConversationState | None:
    """Stan z JSON od klienta; None — inna wersja albo niepoprawny zapis (wtedy stan z historii rozmowy)."""
    if not isinstance(data, dict) or data.get("wersja") not in VERSIONS:
        return None
    try:
        focus = {kind: entity for kind, item in (data.get("fokus") or {}).items()
                 if kind in ENTITY_KINDS and (entity := _entity_from(item)) is not None and entity.kind == kind}
        turn = data.get("tura")
        previous = from_json(data["poprzedni"]) if isinstance(data.get("poprzedni"), dict) else None
        return ConversationState(
            STATE_VERSION, turn if isinstance(turn, int) and turn >= 0 else 0,
            _subject_from(data.get("podmiot")) or Subject(), _frame_from(data.get("rama")) or Frame(),
            _lists_from(data.get("listy")), focus, _act_from(data.get("ostatnia")), _act_from(data.get("ostatnia_rama")),
            _pending_from(data.get("dopytanie")), _frame_from(data.get("inna_rama")),
            _subject_from(data.get("inny_podmiot")), _history_from(data.get("historia")),
            replace(previous, previous=None) if previous is not None else None)
    except (TypeError, ValueError, AttributeError):
        return None


# --- sprawdzenie kluczy w magazynie

def course_key(mk: str | None, name: str, cycle: str) -> str:
    return f"{mk or 'n:' + name}|{cycle}"


def split_key(key: str) -> tuple[str, str]:
    mk, _, cycle = key.rpartition("|")
    return mk, cycle


_INDEX: dict[int, dict[tuple[str, str], tuple[Any, Any]]] = {}


def course_index(store: Any) -> dict[tuple[str, str], tuple[Any, Any]]:
    """(mk albo „n:nazwa”, cykl) → (program, przedmiot) z planów w pamięci magazynu."""
    found = _INDEX.get(id(store))
    if found is None:
        found = {}
        for row in getattr(store, "rows", []):
            for course in row.courses:
                found.setdefault((course.mk or "n:" + course.name, row.cycle), (row, course))
        _INDEX.clear()
        _INDEX[id(store)] = found
    return found


def find_course(store: Any, key: str, frame: Frame | None = None) -> tuple[Any, Any] | None:
    """Program i przedmiot dla klucza encji; przy ramie z innym rocznikiem — ten sam przedmiot (mk) w roczniku ramy
    i jej programie, gdy go ma."""
    mk, cycle = split_key(key)
    index = course_index(store)
    if frame is not None and frame.cycle and frame.cycle != cycle:
        for row in getattr(store, "rows", []):
            if row.cycle != frame.cycle or (frame.programme and row.name != frame.programme):
                continue
            for course in row.courses:
                if (course.mk or "n:" + course.name) == mk:
                    return row, course
    return index.get((mk, cycle))


class _Sprawdzenie:
    """Sprawdzenie stanu od klienta w magazynie (kierunki, roczniki, wydziały, osoby, przedmioty, przepisy)."""

    def __init__(self, store: Any, catalog: Any, persons: set[str] | None) -> None:
        rows = getattr(store, "rows", [])
        self.store, self.catalog, self.persons = store, catalog, persons
        self.names = {row.name for row in rows}
        self.cycles = {row.cycle for row in rows}
        self.codes = set(getattr(store, "faculty_of", {}) or {})
        self.faculties = set((getattr(store, "faculty_of", {}) or {}).values())
        self.people = {full for _, _, full in store.people()} if hasattr(store, "people") else set()

    def frame(self, frame: Frame | None) -> Frame | None:
        if frame is None:
            return None
        if frame.programme not in self.names:
            return Frame()
        rows = [row for row in self.store.rows if row.name == frame.programme]
        speciality = (frame.speciality if frame.speciality and any(frame.speciality in row.blocks for row in rows)
                      else None)
        level = frame.level if frame.level in LEVELS and any(row.level == frame.level for row in rows) else None
        cleaned = replace(frame, code=frame.code if frame.code in self.codes else None,
                          faculty=frame.faculty if frame.faculty in self.faculties else None, level=level,
                          form=frame.form if frame.form in FORMS else None,
                          cycle=frame.cycle if frame.cycle in self.cycles else None, speciality=speciality)
        return replace(cleaned, origin={slot: origin for slot, origin in frame.origin.items()
                                        if cleaned.get(slot) is not None})

    def _law(self, entity: Entity) -> Entity | None:
        titles = getattr(self.catalog, "titles", None) if self.catalog is not None else None
        work = entity.key.partition("|")[0]
        return replace(entity, label=titles.get(work, work)) if titles and work in titles else None

    def entity(self, entity: Entity) -> Entity | None:
        if entity.kind == "przedmiot":
            found = find_course(self.store, entity.key)
            return replace(entity, label=found[1].name) if found else None
        if entity.kind == "osoba":
            return replace(entity, label=entity.key) if entity.key in self.people else None
        if entity.kind == "przepis":
            return self._law(entity)
        limit = 120 if entity.kind in ("specjalnosc", "wariant") else 300
        return replace(entity, label=None) if len(entity.key) < limit else None

    def entities(self, items: tuple[Entity, ...]) -> tuple[Entity, ...]:
        return tuple(entity for entity in (self.entity(item) for item in items) if entity is not None)

    def act(self, act: Act | None) -> Act | None:
        if act is None:
            return None
        courses = tuple(key for key in act.courses if find_course(self.store, key) is not None)
        return replace(act, courses=courses, people=tuple(key for key in act.people if key in self.people))

    def subject(self, subject: Subject | None) -> Subject | None:
        if subject is not None and subject.label and self.persons is not None and subject.label not in self.persons:
            return replace(subject, label=None, gender=None)
        return subject

    def pending(self, pending: Pending | None) -> Pending | None:
        if pending is None:
            return None
        return replace(pending, act=self.act(pending.act) or pending.act, options=self.entities(pending.options))


def rehydrate(state: ConversationState, store: Any, catalog: Any = None,
              persons: set[str] | None = None) -> ConversationState:
    """Stan od klienta po sprawdzeniu w magazynie: nieznany kierunek czyści ramę, nieznane encje wypadają, nazwy
    są odtwarzane z magazynu. `persons` — dozwolone etykiety innej osoby (lematy ze słownika osób)."""
    check = _Sprawdzenie(store, catalog, persons)
    lists = {kind: kept for kind, items in state.lists.items() if (kept := check.entities(items))}
    focus = {kind: entity for kind, item in state.focus.items() if (entity := check.entity(item)) is not None}
    previous = (rehydrate(replace(state.previous, previous=None), store, catalog, persons)
                if state.previous is not None else None)
    return replace(state, frame=check.frame(state.frame) or Frame(), lists=lists, focus=focus,
                   last_act=check.act(state.last_act), last_frame_act=check.act(state.last_frame_act),
                   pending=check.pending(state.pending), other_frame=check.frame(state.other_frame),
                   subject=check.subject(state.subject) or Subject(), other_subject=check.subject(state.other_subject),
                   previous=previous)
