"""Leksykon: jedyne (obok interpretera modelu) miejsce, które czyta surowy tekst wiadomości (zasada Z1).

`scan(text, store, state, profile, day)` daje `Mentions`: wzmianki (kierunek, stopień, forma, rocznik, semestr, inna
osoba, „ja”, odwołania do pokazanych encji, intencje) i resztę — wyrazy treściowe, których nic nie wyjaśniło
(zasada pokrycia Z2: niepusta reszta oznacza, że kod nie rozumie całej wiadomości i pyta model).

`Reading` to flagi pełnego pytania z tych samych wzorców kart co dotąd (`answering/*`): pytanie o zajęcia semestru,
o prowadzącego, o formularz… Wzorce rozpoznają encje ze słownika danych i zostają; o przebiegu rozmowy decyduje
resolver na typach, nie tekst.

`split_clauses` dzieli wiadomość z kilkoma pytaniami („jakie mam zajęcia w tym semestrze i skąd pobrać wniosek
o IOS?”) na zdania, z których każde ma własną intencję.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from ..answering import fees, tools
from ..answering.faculty import asked_matters, asks_topics
from ..answering.people import _people, asked_names, asks_person_courses, asks_who_teaches
from ..answering.question import comparison_periods
from ..answering.studies import (asked_semester, asks_course_list, asks_current_semester, asks_program,
                                 semester_correction, semester_request)
from ..answering.subjects import INTENTS as SUBJECT_INTENTS, _strong, asks_course, wanted_sections
from ..programs.match import (STUDY_PERIOD, _FACULTY_SHORT, Studies, _bare_pattern, _mentions, asked_form, asked_level,
                              expand_course_aliases, matching_courses, mentioned_programs,
                              other_person, studies, without_program)

LEXICON_PATH = Path(__file__).with_name("leksykon.yaml")

# Pytanie nieproste: rok albo data, okresy, zmiany przepisów, porównania, kilka spraw naraz — analizuje je model.
_NOT_PLAIN = re.compile(r"(?<![/\d])(?:19|20)\d{2}(?![/\d])|\brok(?:u|iem|ach)?\b|\bzmieni\w*|\bzmian\w*|\bporówn\w*"
                        r"|\bróżni\w*|\bod\s+kiedy\b|\bdo\s+kiedy\b|\bczy\s+mog[ęe]\b|\bczy\s+muszę\b|\bco\s+grozi\b"
                        r"|\bregulamin\w*|\bprzepis\w*|\bdlaczego\b"
                        r"|\bjak\s+(?:zaliczyć|zdać|dostać|uzyskać|złożyć|napisać|wygląda)\b|\?.+\?", re.IGNORECASE)
_DOWNLOAD = re.compile(r"\bskąd\b|\bgdzie\b|\bdo\s+pobrania\b|\bpobra\w+|\blink\w*|\bpotrzeb\w+|\bszukam\b"
                       r"|\bdaj\b|\bpoproszę\b|\bchc[ęe]\b|\bwyślij\b|\bpokaż\b|\bmasz\b", re.IGNORECASE)
_CONSULTATIONS = re.compile(r"\bkonsultacj\w*|\bdyżur\w*", re.IGNORECASE)
_CYCLE = re.compile(r"\b(20\d{2})\s*/\s*(?:20)?(\d{2})\b")
_CYCLE_TEXT = re.compile(r"(?:rocznik\w*\s+|cykl\w*\s+)?(?:19|20)\d{2}\s*/\s*(?:19|20)?\d{2}", re.IGNORECASE)
_WHO_START = re.compile(r"\W*(?:a\s+)?kto\b", re.IGNORECASE)
# Kontynuacja po liście zajęć semestru: „a z czego mam egzamin?”, „które kończą się egzaminem?”.
_EXAM_FOLLOW = re.compile(r"^\W*(?:a|i|oraz|no)?\s*(?:z\s+(?:czego|jakich|których)|któr\w*|jaki\w*|co)\b[^?]{0,40}?"
                          r"\begzamin\w*", re.IGNORECASE)
_EXAM_TAIL = "— z których przedmiotów jest egzamin?"  # dopisek z dawnych przycisków i historii rozmów
_BARE_SEMESTER = re.compile(r"\b(?:na|w|we|dla|o)\s+(\d{1,2})\s*\.?(?:\s*(?:sem\w*|semestr\w*))?\s*(?=[?.!,]|$)",
                            re.IGNORECASE)
_WORD = re.compile(r"[^\W\d_]{2,}|\d+", re.UNICODE)
# Słowa o studiach, stopniu i formie: wyjaśnione przez sloty ramy (nie zostają w reszcie wiadomości).
_STUDY_WORDS = re.compile(r"\bstudi\w*|\bkierun\w*|\bwydzia\w*|\bstudiuj\w*|\bstudent\w*|\bmagister\w*|\binżynier\w*"
                          r"|\blicencja\w*|\bniestacjonarn\w*|\bstacjonarn\w*|\bzaoczn\w*|\bdzienn\w*|\buzupełniając\w*"
                          r"|\bstopni\w*|\bstopień|\bsemestr\w*|\brocznik\w*|\bcykl\w*|\brok\w*|\bspecjalnoś\w*",
                          re.IGNORECASE)
# Po zaimku wskazującym: okres, rama albo zwrot — to nie odwołanie do pokazanej encji.
_NOT_REFERENCE = re.compile(r"\s+(?:semestr\w*|rok\w*|cykl\w*|tygodni\w*|miesiąc\w*|raz\w*|przypadk\w*|kierunk\w*"
                            r"|wydzia\w*|spraw\w*|tema\w*|pytani\w*|moment\w*|czas\w*|stopni\w*|jest\b|są\b)",
                            re.IGNORECASE)
_TITLE_WORDS = {"dr", "hab", "inż", "prof", "mgr", "lic", "doc", "pan", "pani", "pana"}
# Porównanie dwóch pojęć: „Czym (się) różni (się) A od B?”, „Jaka jest różnica między A a B?”.
_CONCEPTS = (
    re.compile(r"\bczym\s+(?:się\s+)?różni\w*(?:\s+się)?\s+(.+?)\s+od\s+(.+?)\s*[?.!]*$", re.IGNORECASE),
    re.compile(r"\bróżnic\w*\s+(?:jest\s+|są\s+)?(?:po)?między\s+(.+?)\s+a\s+(.+?)\s*[?.!]*$", re.IGNORECASE),
)
# Podział wiadomości z kilkoma pytaniami: spójnik przed nowym pytaniem albo kolejne zdanie pytające.
_QUESTION_START = (r"(?:jakie|jaki|jaka|jakich|które|który|która|kto|kiedy|gdzie|skąd|ile|czy|jak|co|z\s+czego"
                   r"|z\s+jakich|na\s+czym|w\s+jakim|do\s+kiedy|od\s+kiedy)\b")
_JOINT = re.compile(rf"\s*,?\s+\b(?:i|oraz|a\s+także|a\s+też|a\s+do\s+tego|dodatkowo|przy\s+okazji|ponadto|a)\s+"
                    rf"(?=(?:jeszcze\s+|też\s+|także\s+)?{_QUESTION_START})", re.IGNORECASE)
_SENTENCE = re.compile(rf"(?<=[?])\s+(?=\S)|(?<=[.!])\s+(?=(?:a\s+)?{_QUESTION_START})", re.IGNORECASE)


def compiled(pattern: str, whole: bool = True) -> re.Pattern[str]:
    """Wzorzec ze słownika (leksykon.yaml, sprawy formularzy z corpus/wydzialy.yaml) — dane, nie kod."""
    return re.compile(rf"(?<!\w)(?:{pattern})(?!\w)" if whole else pattern, re.IGNORECASE)


@lru_cache(maxsize=1)
def _vocabulary(path: Path = LEXICON_PATH) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))

    return {
        "persons": [(item["lemat"], item.get("rodzaj"), compiled(item["wzorzec"]), bool(item.get("rodzina")))
                    for item in data["inne_osoby"]],
        "strong": [compiled(pattern) for pattern in data["ja_mocne"]],
        "weak": [compiled(pattern) for pattern in data["ja_slabe"]],
        "ordinals": data["porzadkowe"],
        "ordinal": re.compile(r"(?<!\w)(" + "|".join(sorted(data["porzadkowe"], key=len, reverse=True))
                              + r")\w*(?!\w)", re.IGNORECASE),
        "counts": [(compiled(item["wzorzec"]), item["liczba"], bool(item.get("dokladnie"))) for item in data["liczebniki"]],
        "groups": {name: compiled(pattern) for name, pattern in data["grupy"].items()},
        "pronouns": compiled(data["zaimki"]),
        "relative": [(compiled(item["wzorzec"]), item["zmiana"]) for item in data["semestr_wzgledny"]],
        "intents": {name: compiled(pattern) for name, pattern in data["intencje"].items()},
        "small_talk": re.compile(rf"^\W*(?:{data['rozmowa']})(?:\W+(?:{data['rozmowa']}))*\W*$", re.IGNORECASE),
        "fillers": set(data["wypelniacze"].lower().replace(",", " ").split()),
        "lemmas": {item["lemat"] for item in data["inne_osoby"]},
        "before_semester": compiled(data["przed_semestrem"], whole=False),
        "question_start": compiled(data["pytanie_poczatek"], whole=False),
        "after_reference": compiled(data["po_odwolaniu"], whole=False),
        "genitive": {item["lemat"]: item.get("dopelniacz", item["lemat"]) for item in data["inne_osoby"]},
    }


@lru_cache(maxsize=1)
def _matter_patterns() -> tuple[re.Pattern[str], ...]:
    from ..answering.faculty import matters

    return tuple(compiled(matter["pytanie"], whole=False) for name, matter in matters().items()
                 if name != "inne" and matter.get("pytanie"))


def person_lemmas() -> set[str]:
    return set(_vocabulary()["lemmas"])


def genitive(lemma: str) -> str:
    """„współlokator” → „współlokatora” (napisy przycisków powrotu)."""
    return _vocabulary()["genitive"].get(lemma, lemma)


@dataclass(frozen=True)
class Mention:
    kind: str
    value: Any
    span: tuple[int, int]
    strength: str = "strong"


@dataclass(frozen=True)
class Reference:
    """Odwołanie do pokazanej encji: porządkowe („ten drugi”), zaimek („go”), liczba z grupą („te dwa egzaminy”),
    „ostatni”. `group` — rzeczownik przy odwołaniu (egzaminy, przedmiot, osoba)."""

    kind: str  # ordinal | pronoun | count
    number: int | None = None  # pozycja (od 1; -1 — ostatni)
    count: int | None = None
    exact: bool = False
    group: str | None = None


@dataclass
class Reading:
    """Co pytanie mówi o danych studiów — flagi z wzorców kart (pełne pytanie)."""

    text: str
    plain: bool = False
    candidate: bool = False  # odpowiedź może dać sam szablon z danych (rozstrzyga zbudowana karta)
    cohort: str | None = None  # rocznik podany wprost
    other: bool = False  # pytanie o studia innej osoby
    tool: str | None = None  # kalkulator | specjalnosci | tresci
    fee: bool = False
    fee_amount: bool = False
    person_courses: bool = False
    named_person: bool = False  # wyraz, który może być nazwiskiem (tytuł, wielka litera)
    who_teaches: bool = False
    who_start: bool = False  # pytanie zaczyna się od „kto”
    semester_list: bool = False
    semester: int | None = None
    listing: bool = False  # parametr programu (ile semestrów, ECTS…)
    listing_count: bool = False  # pytanie o liczbę (ile semestrów, godzin, ECTS) — metryczka, nie plan
    course_list: bool = False
    course: bool = False  # pytanie o przedmiot
    topics: bool = False
    download: bool = False
    matters: bool = False  # sprawa formularza z wykazu wydziałów (urlop, IOS, wpis warunkowy…)
    consultations: bool = False
    exams: bool = False
    concept: tuple[str, str] | None = None
    subject_intents: list[str] = field(default_factory=list)

    def intent(self) -> str | None:
        """Główna intencja danych pytania (kolejność jak w potoku odpowiedzi); None — pytanie o przepisy albo
        kontynuacja bez własnej treści."""
        if self.tool:
            return {"kalkulator": "kalkulator_niezdania", "specjalnosci": "specjalnosci", "tresci": "tresci"}[self.tool]
        if self.fee:
            return "oplata_powtarzanie"
        if self.person_courses and self.named_person:
            return "konsultacje" if self.consultations else "przedmioty_osoby"
        if self.semester_list:
            return "egzaminy" if self.exams else "plan_semestru"
        if self.listing or self.course_list:
            return "program"
        if self.topics:
            return "zagadnienia_dyplomowe"
        if self.course:
            return "prowadzacy" if self.subject_intents == ["prowadzący"] else "przedmiot"
        if self.who_teaches:
            return "prowadzacy"
        if self.download and self.matters:
            return "formularz"
        return None


def cycle_in(text: str) -> str | None:
    """Rocznik podany wprost („rocznik 2024/2025”, „2024/25”) — bez analizy pytania przez model."""
    match = _CYCLE.search(text)
    if not match or int(match.group(2)) != (int(match.group(1)) + 1) % 100:
        return None
    return f"{match.group(1)}/{int(match.group(1)) + 1}"


def without_cycle(text: str) -> str:
    """Wiadomość bez rocznika (odpowiedź na dopytanie o rocznik z czymś więcej: „2024/2025, WEiI, bazy danych”)."""
    return _CYCLE_TEXT.sub("", text).strip(" ,.;")


def concept_pair(text: str) -> tuple[str, str] | None:
    """Dwa porównywane pojęcia z pytania („urlop zdrowotny”, „urlopu nieuwarunkowanego”); None bez porównania."""
    for pattern in _CONCEPTS:
        if match := pattern.search(text.strip()):
            first, second = (part.strip(" ,") for part in match.groups())
            if len(first.split()) <= 8 and len(second.split()) <= 8:
                return first, second
    return None


def plain(text: str) -> bool:
    """Pytanie proste: bez dat, okresów, porównań i łączenia spraw (analiza pytania przez model nic by nie dodała)."""
    return len(text) <= 220 and not _NOT_PLAIN.search(text)


def read(text: str) -> Reading:
    """Flagi pełnego pytania (te same wzorce kart co w potoku odpowiedzi)."""
    wants, number = semester_request(text)
    exam_tail = _EXAM_TAIL in text
    tool = ("kalkulator" if tools.asks_fail(text) else "specjalnosci" if tools.asks_compare(text)
            else "tresci" if tools.asks_content(text) else None)
    who = asks_who_teaches(text)
    reading = Reading(
        text=text, plain=plain(text), cohort=cycle_in(text), other=other_person(text), tool=tool,
        fee=fees.asks_repeat_fee(text), fee_amount=fees.asks_amount(text), person_courses=asks_person_courses(text),
        named_person=bool(asked_names(text)),
        who_teaches=who, who_start=bool(who and _WHO_START.match(text)), semester_list=wants, semester=number,
        listing=asks_program(text), course_list=asks_course_list(text), course=asks_course(text),
        topics=asks_topics(text), download=bool(_DOWNLOAD.search(text)), consultations=bool(_CONSULTATIONS.search(text)),
        matters=bool(asked_matters(text)),
        listing_count=bool(_vocabulary()["intents"]["program"].search(text)) and asks_program(text),
        exams=exam_tail, concept=concept_pair(text), subject_intents=wanted_sections(text)[1])
    reading.candidate = reading.plain and bool(
        wants or reading.person_courses or reading.who_start or reading.consultations or reading.topics
        or reading.download or (reading.fee and reading.fee_amount))
    return reading


# --- wzmianki

@dataclass
class Mentions:
    text: str
    items: tuple[Mention, ...]
    residue: tuple[str, ...]
    reading: Reading
    found: Studies = field(default_factory=Studies)  # kierunek, stopień, forma, wydział i specjalność z wiadomości

    def first(self, kind: str) -> Mention | None:
        return next((item for item in self.items if item.kind == kind), None)

    def all(self, kind: str) -> list[Mention]:
        return [item for item in self.items if item.kind == kind]

    def has(self, kind: str, strength: str | None = None) -> bool:
        return any(item.kind == kind and (strength is None or item.strength == strength) for item in self.items)

    def value(self, kind: str) -> Any:
        found = self.first(kind)
        return found.value if found is not None else None

    @property
    def length(self) -> int:
        """Liczba wyrazów wiadomości (krótka kontynuacja: „a egzaminy?”, „a o IOS?”)."""
        return len(self.text.split())

    @property
    def intents(self) -> list[str]:
        return [item.value for item in self.items if item.kind == "intencja"]

    @property
    def small_talk(self) -> bool:
        return self.has("rozmowa")


def _level_word(text: str) -> str | None:
    """Stopień w krótkiej odpowiedzi na dopytanie („pierwszy stopień”, „II stopień”, „magisterka”)."""
    if re.search(r"\b(?:II|drug\w*)\s+stopie[nń]\b|\bmagisterk\w*|\bmgr\b", text, re.IGNORECASE):
        return "drugiego stopnia"
    if re.search(r"\b(?:I|pierwsz\w*)\s+stopie[nń]\b|\binżynierk\w*|\blicencjat\w*", text, re.IGNORECASE):
        return "pierwszego stopnia"
    return None


def _spans(pattern: re.Pattern[str], text: str) -> list[tuple[int, int]]:
    return [match.span() for match in pattern.finditer(text)]


def _programme_spans(name: str, text: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    for pattern in _mentions(name):
        spans += _spans(pattern, text)
    spans += _spans(_bare_pattern(name), text)
    return spans


def _semester(text: str, frame_semester: int | None) -> tuple[Any, tuple[int, int]] | None:
    """(wartość, zakres) semestru: („abs”, n), („current”, None) albo („rel”, przesunięcie)."""
    number = asked_semester(text)
    if number:
        match = STUDY_PERIOD.search(text)
        return ("abs", number), match.span() if match else (0, 0)
    correction = semester_correction(text)
    if correction:
        return ("abs", correction), (0, len(text))
    for pattern, shift in _vocabulary()["relative"]:
        if match := pattern.search(text):
            return ("rel", shift), match.span()
    if asks_current_semester(text):
        match = re.search(r"\b(?:w|na|o)\s+(?:tym|bieżącym|obecnym|aktualnym)\s+semestr\w*|\bteraz\b", text,
                          re.IGNORECASE)
        return ("current", None), match.span() if match else (0, 0)
    if match := _BARE_SEMESTER.search(text):
        value = int(match.group(1))
        if 1 <= value <= 12:
            return ("abs", value), match.span()
    return None


def _references(text: str) -> list[tuple[Reference, tuple[int, int]]]:
    vocabulary = _vocabulary()
    found: list[tuple[Reference, tuple[int, int]]] = []
    groups = vocabulary["groups"]

    def group_after(end: int) -> tuple[str | None, int]:
        tail = text[end:end + 40]
        match = re.match(r"\s*(?:z\s+(?:nich|listy|tych)\s*)?(\w+)", tail)
        if match:
            for name, pattern in groups.items():
                if pattern.fullmatch(match.group(1)):
                    return name, end + match.end()
        return None, end

    for match in vocabulary["ordinal"].finditer(text):
        after = text[match.end():match.end() + 20]
        if vocabulary["before_semester"].search(text[:match.start()]) and \
                not vocabulary["after_reference"].match(after):
            continue  # „a na pierwszym?”, „a w drugim?” — semestr (korekta), nie odwołanie do listy
        if re.match(r"\s*(?:semestr|stopi|stopn|rok|roku|kursu|cykl)", after, re.IGNORECASE):
            continue  # „drugi stopień”, „drugim semestrze” — slot ramy, nie odwołanie
        if re.match(r"\s*(?:i|oraz|lub|albo)\s+\w+\s+(?:semestr|stopi|stopn|rok)", after, re.IGNORECASE):
            continue
        number = vocabulary["ordinals"][match.group(1).lower()]
        group, end = group_after(match.end())
        count = None
        exact = False
        start = match.start()
        for pattern, value, strict in vocabulary["counts"]:
            before = text[max(0, match.start() - 14):match.start()]
            if found_count := pattern.search(before):
                count, exact = value, strict
                start = max(0, match.start() - 14) + found_count.start()
        if count is not None:
            found.append((Reference("count", number=number, count=count, exact=exact, group=group), (start, end)))
        else:
            found.append((Reference("ordinal", number=number, group=group), (match.start(), end)))
    if not found:
        for pattern, value, strict in vocabulary["counts"]:
            for match in pattern.finditer(text):
                group, end = group_after(match.end())
                if group is not None or strict:
                    found.append((Reference("count", number=1, count=value, exact=strict, group=group),
                                  (match.start(), end)))
    if not found:
        for match in vocabulary["pronouns"].finditer(text):
            if _NOT_REFERENCE.match(text[match.end():match.end() + 24]):
                continue  # „w tym semestrze”, „w tym roku”, „na tym kierunku” — okres albo rama, nie odwołanie
            found.append((Reference("pronoun"), match.span()))
    return found


def _person(text: str, has_frame: bool, data_intent: bool) -> tuple[str, str | None, tuple[int, int]] | None:
    study = other_person(text)
    for lemma, gender, pattern, family in _vocabulary()["persons"]:
        match = pattern.search(text)
        if match is None:
            continue
        if study or (not family and (data_intent or has_frame)):
            return lemma, gender, match.span()
    return None


def scan(text: str, store: Any, state: Any = None, profile: Any = None, day: date | None = None) -> Mentions:
    """Wzmianki w wiadomości i jej reszta (wyrazy treściowe bez wyjaśnienia)."""
    vocabulary = _vocabulary()
    reading = read(text)
    if store is not None and hasattr(store, "people") and reading.named_person:
        # Nazwisko z kart przedmiotów, a nie dowolny wyraz z wielkiej litery („Twój współlokator”).
        reading.named_person = bool(named_people(text, store)[1])
    items: list[Mention] = []
    explained: list[tuple[int, int]] = []
    frame = getattr(state, "frame", None)
    has_frame = frame is not None and not frame.empty

    found = studies(text, store, None, None) if store is not None else Studies()
    names = mentioned_programs(text, store) if store is not None and getattr(store, "rows", None) else []
    if names:
        items.append(Mention("kierunek", names[0], (0, 0)))
        for name in names:
            explained += _programme_spans(name, text)
    if level := (asked_level(text) or _level_word(text)):
        items.append(Mention("stopien", level, (0, 0)))
    if form := asked_form(text):
        items.append(Mention("forma", form, (0, 0)))
    if faculty := _FACULTY_SHORT.search(text):
        items.append(Mention("wydzial", faculty.group(0), faculty.span()))
        explained.append(faculty.span())
    if cycle := cycle_in(text):
        items.append(Mention("rocznik", cycle, (0, 0)))
        explained += _spans(_CYCLE_TEXT, text)
    explained += _spans(STUDY_PERIOD, text)
    if found.block:
        items.append(Mention("specjalnosc", found.block, (0, 0)))
    semester = _semester(text, getattr(frame, "semester", None))
    if semester is not None:
        items.append(Mention("semestr", semester[0], semester[1]))
        explained.append(semester[1])

    data_intent = reading.intent() is not None
    talking = getattr(state, "turn", 0) > 0
    if person := _person(text, has_frame or talking, data_intent):
        items.append(Mention("inna_osoba", (person[0], person[1]), person[2]))
        explained.append(person[2])
    for pattern in vocabulary["strong"]:
        for match in pattern.finditer(text):
            items.append(Mention("ja", True, match.span(), "strong"))
            explained.append(match.span())
    if not any(item.kind == "ja" for item in items):
        for pattern in vocabulary["weak"]:
            if match := pattern.search(text):
                items.append(Mention("ja", True, match.span(), "weak"))
                break
    for reference, span in _references(text):
        items.append(Mention("odwolanie", reference, span))
        explained.append(span)
    for name, pattern in vocabulary["intents"].items():
        spans = _spans(pattern, text)
        if spans:
            items.append(Mention("intencja", name, spans[0]))
            explained += spans
    if vocabulary["small_talk"].match(text):
        items.append(Mention("rozmowa", True, (0, len(text))))
        explained.append((0, len(text)))
    people_words = {word.lower() for word in asked_names(text)}
    for pattern in (pattern for _, pattern, _ in SUBJECT_INTENTS):
        explained += _spans(pattern, text)
    explained += _spans(_DOWNLOAD, text) + _spans(_CONSULTATIONS, text) + _spans(_STUDY_WORDS, text)
    for pattern in _matter_patterns():
        explained += _spans(pattern, text)  # sprawy formularzy z wykazu wydziałów („IOS”, „urlop dziekański”)

    courses = _course_words(text, store, frame, state)
    residue = []
    for match in _WORD.finditer(text):
        word = match.group(0)
        lower = word.lower()
        if lower.isdigit() or lower in vocabulary["fillers"] or lower in _TITLE_WORDS or lower in people_words:
            continue
        if any(start <= match.start() and match.end() <= end for start, end in explained):
            continue
        if lower[:5] in courses:
            continue
        residue.append(lower)
    return Mentions(text, tuple(items), tuple(residue), reading, found)


def _course_words(text: str, store: Any, frame: Any, state: Any) -> set[str]:
    """Przedrostki wyrazów nazw przedmiotów wskazanych w wiadomości (z ramy i pokazanych list)."""
    words: set[str] = set()
    names: list[str] = []
    for entity in (getattr(state, "lists", {}) or {}).get("przedmiot", ()):
        if entity.label:
            names.append(entity.label)
    row = _frame_row(store, frame)
    if row is not None:
        names += [course.name for course in named_courses(text, row, getattr(frame, "speciality", None), row.name)]
    for name in names:
        own = {word[:5] for word in re.findall(r"[^\W\d_]{3,}", name.lower())}
        asked = {word[:5] for word in re.findall(r"[^\W\d_]{3,}", text.lower())}
        if own & asked:
            words |= own
    return words


def _frame_row(store: Any, frame: Any) -> Any:
    if store is None or frame is None or frame.empty or not hasattr(store, "find"):
        return None
    rows = store.find(frame.programme, frame.level, frame.form, frame.cycle, code=frame.code)
    if not rows and frame.cycle:
        rows = store.find(frame.programme, frame.level, frame.form, code=frame.code)
    return next((row for row in rows if row.form == "stacjonarne"), rows[0]) if rows else None


def named_courses(text: str, row: Any, block: str | None, exclude: str | None) -> list[Any]:
    """Przedmioty programu nazwane w wiadomości (pewne dopasowanie po nazwie, jak karta przedmiotu)."""
    own = row.courses_in(block)
    expanded = expand_course_aliases(without_program(text, exclude), own)
    return [course for course in matching_courses(text, replace(row, courses=own), exclude=exclude)
            if _strong(expanded, course, exclude)]


def listed_by_name(text: str, entities: tuple[Any, ...]) -> list[Any]:
    """Encje z pokazanej listy nazwane w wiadomości (wszystkie wyrazy nazwy od 4 liter, przedrostkami)."""
    asked = {word[:5] for word in re.findall(r"[^\W\d_]{4,}", text.lower())}
    found = []
    for entity in entities:
        own = {word[:5] for word in re.findall(r"[^\W\d_]{4,}", (entity.label or "").lower())}
        if own and own <= asked:
            found.append(entity)
    return found


def named_people(text: str, store: Any) -> tuple[list[str], list[tuple[str, str, str]], bool]:
    """Osoby z kart przedmiotów nazwane w wiadomości (nazwisko, zawężone imieniem i tytułem)."""
    if store is None or not hasattr(store, "people"):
        return [], [], False
    return _people(text, store)


def term_in(text: str) -> str | None:
    """Zakres zajęć osoby: teraz | letni | zimowy | wszystkie; None — bez zawężenia."""
    if re.search(r"\bletni\w*|\b(?:w\s+)?(?:przyszłym|następnym|kolejnym)\s+semestrze|\bw\s+lecie\b", text,
                 re.IGNORECASE):
        return "letni"
    if re.search(r"\bzimow\w*", text, re.IGNORECASE):
        return "zimowy"
    if re.search(r"\bw\s+(?:tym|bieżącym|obecnym)\s+semestrze|\bteraz\b|\bobecnie\b|\baktualnie\b", text,
                 re.IGNORECASE):
        return "teraz"
    if re.search(r"\bwe?\s+wszystkich\s+semestr\w*|\bw\s+całym\s+roku\b|\bogółem\b|\błącznie\b|\bw\s+ogóle\b"
                 r"|\bnic\s+więcej\b|\btylko\s+tyle\b|\bwięcej\b", text, re.IGNORECASE):
        return "wszystkie"
    return None


def topic_in(text: str) -> str:
    """Treść sprawy (formularz, temat) — wiadomość bez wyrazów pytania; do kart, które szukają po słowach."""
    return text.strip()


def comparison(text: str, day: date) -> list:
    """Okresy porównania z własnych słów osoby pytającej („teraz a rok wcześniej”)."""
    return comparison_periods(text, day)


def exam_follow(text: str) -> bool:
    return bool(_EXAM_FOLLOW.search(text)) and len(text.split()) <= 10


# --- pytania łączone

def _content(text: str) -> int:
    fillers = _vocabulary()["fillers"]
    return len([word for word in _WORD.findall(text) if word.lower() not in fillers and not word.isdigit()])


def _substantive(piece: str) -> bool:
    """Część wiadomości jest osobnym pytaniem: pytaniem (słowo pytające na początku albo znak zapytania na końcu),
    a do tego co najmniej dwa wyrazy treściowe albo intencja bez argumentu („z czego mam egzaminy?”, „skąd pobrać
    wniosek?”). „Kto prowadzi” bez przedmiotu i zdanie z kontekstem („Zaczynam studia w tym roku.”) nie są osobnym
    pytaniem."""
    if not (_vocabulary()["question_start"].match(piece) or piece.rstrip().endswith("?")):
        return False
    if _content(piece) >= 2:
        return True
    reading = read(piece)
    if exam_follow(piece) or reading.semester_list or reading.listing or reading.topics:
        return True
    return reading.download and _content(piece) >= 1


def split_clauses(text: str) -> list[str]:
    """Zdania z osobnymi pytaniami: spójnik przed nowym pytaniem („… i skąd pobrać wniosek?”) albo kolejne zdanie
    pytające. Nazwy z „i” („Inżynieria i analiza danych”, „Statystyka … i Analizy …”) nie dzielą wiadomości: po
    spójniku musi stać słowo pytające, a każda część być osobnym pytaniem (`_substantive`)."""
    parts = [text.strip()]
    for pattern in (_SENTENCE, _JOINT):
        split: list[str] = []
        for part in parts:
            pieces = [piece.strip(" ,;") for piece in pattern.split(part) if piece and piece.strip(" ,;")]
            if len(pieces) > 1 and all(_substantive(piece) for piece in pieces):
                split += pieces
            else:
                split.append(part)
        parts = split
    return [part if part.endswith(("?", ".", "!")) else part + "?" for part in parts] if len(parts) > 1 else parts
