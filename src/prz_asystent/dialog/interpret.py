"""Interpreter modelu: jedno wywołanie Bielika, gdy kod nie rozumie całej wiadomości (zasada pokrycia). Zwraca tę
samą strukturę, którą buduje leksykon — deltę slotów (`TurnDelta`), a nie przepisane zdanie. Zastępuje dawne
przepisywanie pytania z rozmowy i postać kanoniczną.

Kod pilnuje modelu (`guard`, zasada Z10): wartość slotu, której nie ma w wiadomości, jest odrzucana; numery spoza
pokazanych list wypadają; nazwy przedmiotów i osób muszą się dać dopasować w magazynie; powrót do studiów osoby
pytającej wymaga jej wyraźnego zwrotu; intencja „przepisy” blokuje odpowiedź z danych.
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any, Literal

from pydantic import BaseModel, Field

from ..llm import LLMError
from ..programs.match import asked_form, asked_level, key, mentioned_programs
from . import lexicon, render
from .lexicon import Mentions
from .state import Act, ConversationState, Frame, Subject, course_key, frame_of

INTERPRET_DEADLINE = 8.0

Intent = Literal["plan_semestru", "egzaminy", "program", "przedmiot", "prowadzacy", "przedmioty_osoby", "konsultacje",
                 "formularz", "oplata_powtarzanie", "kalkulator_niezdania", "zagadnienia_dyplomowe", "tresci",
                 "specjalnosci", "przepisy", "rozmowa", "niejasne"]


class TurnDelta(BaseModel):
    """Schemat płaski (dostawca gubi modele zagnieżdżone)."""

    intencja: Intent = Field(description="czego dotyczy nowa wiadomość")
    podmiot: Literal["bez_zmian", "ja", "inna_osoba", "inny_kierunek"] = Field(
        "bez_zmian", description="czyje studia: zmień tylko, gdy wiadomość mówi o kimś innym niż dotąd")
    osoba: str | None = Field(None, description="jak pytający nazywa inną osobę (np. współlokator)")
    kierunek: str | None = Field(None, description="kierunek dosłownie z nowej wiadomości")
    wydzial: str | None = None
    stopien: Literal["pierwszego stopnia", "drugiego stopnia", "jednolite magisterskie"] | None = None
    forma: Literal["stacjonarne", "niestacjonarne"] | None = None
    rocznik: str | None = Field(None, description="np. 2024/2025, tylko gdy podaje go nowa wiadomość")
    semestr: int | None = Field(None, description="numer semestru, tylko gdy podaje go nowa wiadomość")
    semestr_przesuniecie: int | None = Field(None, description="„rok wyżej” = 2, „poprzedni” = -1")
    przedmioty: list[int] = Field(default_factory=list, description="numery z listy „Pokazane przedmioty”")
    przedmiot_nazwa: str | None = Field(None, description="przedmiot nazwany wprost, spoza listy")
    osoby: list[int] = Field(default_factory=list, description="numery z listy „Pokazane osoby”")
    osoba_nazwisko: str | None = None
    temat: str | None = Field(None, description="sprawa formularza albo temat treści kształcenia")
    pytanie_samodzielne: str | None = Field(None, description="tylko dla „przepisy”: pełne pytanie zrozumiałe bez "
                                                              "rozmowy")


PROMPT = """Rozumiesz nową wiadomość w rozmowie z asystentem Politechniki Rzeszowskiej i wypełniasz pola JSON. \
Nie odpowiadasz na pytanie.

System ma w bazie: plany studiów (przedmioty każdego semestru, godziny, ECTS, egzaminy), karty przedmiotów (zaliczenie, \
literatura, treści, prowadzący), prowadzących z konsultacjami, zagadnienia na egzamin dyplomowy, formularze dziekanatu \
(wnioski, podania, druki) i stawki opłat za powtarzanie zajęć. Osobno ma przepisy (regulaminy, zarządzenia, ustawę).

Intencje:
- plan_semestru — jakie zajęcia/przedmioty są (były, będą) na semestrze, plan na semestr, także razem z pytaniem \
o egzaminy; „co mam teraz na studiach”, „pokaż mój plan”;
- egzaminy — tylko z czego są egzaminy w całym semestrze (wiadomość NIE wymienia przedmiotu);
- program — parametry kierunku z programu studiów: ile trwa, ile semestrów, ECTS, godzin, praktyki, tytuł zawodowy;
- przedmiot — wiadomość wymienia przedmiot z nazwy: zaliczenie, egzamin czy zaliczenie, literatura, treści, ECTS, \
godziny, semestr tego przedmiotu;
- prowadzacy — KTO prowadzi przedmiot wymieniony z nazwy albo z listy (nie: co prowadzi osoba);
- przedmioty_osoby — jakie przedmioty prowadzi osoba (nazwisko), czego uczy, z czym ma zajęcia, co prowadzi w semestrze;
- konsultacje — kiedy osoba ma konsultacje, jak się z nią skontaktować;
- formularz — potrzebny wniosek, podanie, druk, wzór pisma, „papier”; sprawę wpisz w „temat” (np. urlop dziekański, \
urlop zdrowotny, indywidualna organizacja studiów, wpis warunkowy, powtarzanie zajęć, wznowienie studiów);
- oplata_powtarzanie — ile kosztuje powtarzanie przedmiotu;
- kalkulator_niezdania — co będzie, jeśli nie zda przedmiotów, warunek, dług ECTS;
- zagadnienia_dyplomowe — pytania/zagadnienia na obronę, egzamin dyplomowy;
- tresci — gdzie/na jakim przedmiocie uczy się tematu albo technologii, czy na kierunku jest coś o temacie (SAP, \
sieci neuronowe, cyberbezpieczeństwo); temat wpisz w „temat”, nie w „przedmiot_nazwa”;
- specjalnosci — porównanie albo wybór specjalności, przedmioty do wyboru (obieralne, wybieralne);
- przepisy — wszystko inne: zasady, prawa i obowiązki, terminy, stypendia, urlopy (zasady, nie druk), skreślenia, \
rekrutacja, akademiki, praca na uczelni, kwoty stypendiów, czesne, terminy sesji i kalendarz roku akademickiego; \
wtedy wpisz „pytanie_samodzielne”: pełne pytanie zrozumiałe bez rozmowy. Gdy pytanie łączy zasady z drukiem („jak \
dostać IOS i jaki wniosek złożyć?”), wybierz „przepisy”;
- rozmowa — podziękowanie, potwierdzenie, powitanie;
- niejasne — nie da się ustalić.

Zasady:
- Wypełnij tylko to, co wynika z NOWEJ wiadomości. Nie przepisuj wartości z kontekstu ani z konta osoby (kierunku, \
stopnia, formy, rocznika, semestru) — kod je zachowa sam. Brak informacji = null; nie pisz „bez_zmian” w polach \
innych niż „podmiot”.
- Wiadomość bez nowej intencji („a na 3?”, „a u mnie?”, „a na zaocznych?”) powtarza poprzednią intencję.
- „podmiot” zmieniaj tylko wtedy, gdy wiadomość mówi o kimś innym niż dotąd: „ja” — osoba pytająca wraca do \
swoich studiów („u mnie”, „na moim kierunku”); „inna_osoba” — współlokator, koleżanka…; „inny_kierunek” — inny \
kierunek bez osoby.
- „przedmioty” i „osoby” to numery z list w kontekście, gdy wiadomość się do nich odwołuje („ten pierwszy”, „te dwa \
egzaminy”, „go”).
- Inżynierskie/licencjackie = pierwszego stopnia, magisterskie = drugiego stopnia, zaoczne = niestacjonarne."""


def interpret(llm: Any, state: ConversationState, utterance: str, profile: Any = None,
              history: list | None = None, store: Any = None) -> TurnDelta | None:
    """Delta tury z modelu; None przy błędzie modelu albo po czasie (wynik awaryjny z leksykonu)."""
    from .resolver import profile_studies

    mine = profile_studies(profile, store) if store is not None else None
    last = (history[-1].question, history[-1].answer or "") if history else None
    block = render.context_block(state, frame_of(mine, "profil") if mine is not None and mine.name else None, last,
                                 utterance)
    try:
        return llm.structured([{"role": "system", "content": PROMPT}, {"role": "user", "content": block}], TurnDelta,
                              max_tokens=400, deadline=INTERPRET_DEADLINE)
    except LLMError:
        return None


def _words(text: str) -> set[str]:
    return {word[:5] for word in re.findall(r"[^\W\d_]{4,}", text.lower())}


def guard(delta: TurnDelta, mentions: Mentions, state: ConversationState, store: Any) -> TurnDelta:
    """Delta bez wartości, których nie ma w wiadomości (Z10)."""
    text = mentions.text
    changes: dict[str, Any] = {}
    if delta.stopien and not asked_level(text):
        changes["stopien"] = None
    if delta.forma and not asked_form(text):
        changes["forma"] = None
    if delta.rocznik and not (lexicon.cycle_in(text) or delta.rocznik[:4] in text):
        changes["rocznik"] = None
    if delta.semestr is not None:
        value = mentions.value("semestr")
        if not ((value is not None and value[0] == "abs" and value[1] == delta.semestr)
                or re.search(rf"(?<!\d){delta.semestr}(?!\d)", text)):
            changes["semestr"] = None
    if delta.semestr_przesuniecie is not None:
        value = mentions.value("semestr")
        if value is None or value[0] != "rel":
            changes["semestr_przesuniecie"] = None
    if delta.kierunek:
        names = mentioned_programs(delta.kierunek, store) if store is not None else []
        found = names[0] if names else next((name for name in getattr(store, "names", [])
                                             if key(name) == key(delta.kierunek)), None)
        if found is None or not (mentions.found.name == found or _words(found) & _words(text)):
            changes["kierunek"] = None
        else:
            changes["kierunek"] = found
    if delta.wydzial and delta.wydzial not in text:
        changes["wydzial"] = None
    shown = len(state.lists.get("przedmiot", ()))
    changes["przedmioty"] = [number for number in delta.przedmioty if 1 <= number <= shown]
    people = len(state.lists.get("osoba", ()))
    changes["osoby"] = [number for number in delta.osoby if 1 <= number <= people]
    if delta.przedmiot_nazwa and not (_words(delta.przedmiot_nazwa) & _words(text)):
        changes["przedmiot_nazwa"] = None
    if delta.osoba_nazwisko and not lexicon.named_people(delta.osoba_nazwisko, store)[1]:
        changes["osoba_nazwisko"] = None
    if delta.podmiot == "ja" and state.subject.mode != "self" and not mentions.has("ja", "strong"):
        changes["podmiot"] = "bez_zmian"  # decyzja 2: powrót do profilu tylko po wyraźnym zwrocie
    if delta.podmiot == "inna_osoba" and not mentions.has("inna_osoba") and state.subject.mode != "other_person":
        changes["podmiot"] = "bez_zmian"
    return delta.model_copy(update=changes)


def apply_delta(delta: TurnDelta, mentions: Mentions, state: ConversationState, subject: Subject, frame: Frame,
                act: Act, store: Any, mine: Any) -> tuple[Subject, Frame, Act, dict[str, Any]] | None:
    """Delta po kontroli nałożona na wynik leksykonu (podmiot, rama, intencja z argumentami)."""
    from .resolver import _courses_of, _people_rows, _row, merge_frame

    delta = guard(delta, mentions, state, store)
    extra: dict[str, Any] = {}
    if delta.intencja == "niejasne" and act.intent == "przepisy":
        return None
    if delta.podmiot == "ja" and mine is not None and subject.mode != "self":
        subject, frame = Subject("self"), frame_of(mine, "profil")
    elif delta.podmiot == "inna_osoba" and subject.mode != "other_person":
        label = mentions.value("inna_osoba")
        subject = Subject("other_person", label[0] if label else (delta.osoba or None),
                          label[1] if label else None)
        frame = Frame()
    slots: dict[str, Any] = {}
    for field, slot in (("kierunek", "programme"), ("stopien", "level"), ("forma", "form"), ("rocznik", "cycle"),
                        ("wydzial", "faculty")):
        value = getattr(delta, field)
        if value:
            slots[slot] = value
    if delta.semestr:
        slots["semester"] = delta.semestr
    elif delta.semestr_przesuniecie and frame.semester:
        target = frame.semester + delta.semestr_przesuniecie
        if 1 <= target <= 12:
            slots["semester"] = target
    if slots:
        frame = merge_frame(frame, slots, store, "pytanie")
    intent = act.intent if delta.intencja in ("niejasne",) else delta.intencja
    if intent == "rozmowa":
        intent = act.intent if act.intent != "przepisy" else "rozmowa"
    # Pomyłki modelu poprawiane w kodzie: osoba bez przedmiotu — przedmioty tej osoby; „przedmiot”, którego nie ma
    # w programie ani na liście (SAP, cyberbezpieczeństwo) — temat treści kształcenia.
    has_person = bool(delta.osoba_nazwisko or delta.osoby or mentions.reading.named_person)
    if intent == "prowadzacy" and has_person and not (delta.przedmiot_nazwa or delta.przedmioty):
        intent = "przedmioty_osoby"
    if intent == "przedmiot" and delta.przedmiot_nazwa and not delta.przedmioty and not mentions.reading.course:
        row = _row(store, frame)
        if row is None or not lexicon.named_courses(delta.przedmiot_nazwa, row, frame.speciality, row.name):
            intent, delta = "tresci", delta.model_copy(update={"temat": delta.temat or delta.przedmiot_nazwa,
                                                                "przedmiot_nazwa": None})
    new = Act(intent, topic=delta.temat or act.topic, term=act.term or lexicon.term_in(mentions.text),
              only_exams=intent == "egzaminy")
    if delta.przedmioty:
        keys = [state.lists["przedmiot"][number - 1].key for number in delta.przedmioty]
        extra["courses"] = _courses_of(store, tuple(keys), frame)
        new = replace(new, courses=tuple(keys))
    elif delta.przedmiot_nazwa and not mentions.reading.course and (row := _row(store, frame)) is not None:
        # Pytanie, które samo nazywa przedmiot, karta dopasowuje po słowach jak dotąd; nazwa od modelu — tylko gdy
        # wzorce kart nie rozpoznały pytania o przedmiot.
        courses = lexicon.named_courses(delta.przedmiot_nazwa, row, frame.speciality, row.name)[:2]
        if courses:
            extra["courses"] = courses
            new = replace(new, courses=tuple(course_key(course.mk, course.name, row.cycle) for course in courses))
    elif act.courses and intent == act.intent:
        new = replace(new, courses=act.courses)
    if delta.osoby:
        keys = [state.lists["osoba"][number - 1].key for number in delta.osoby]
        extra["people"] = _people_rows(store, keys)
        new = replace(new, people=tuple(keys))
    elif delta.osoba_nazwisko:
        people = lexicon.named_people(delta.osoba_nazwisko, store)[1]
        if len(people) == 1:
            extra["people"] = people
            new = replace(new, people=(people[0][2],))
    elif act.people and intent == act.intent:
        new = replace(new, people=act.people)
    if intent == "przepisy" and delta.pytanie_samodzielne:
        extra["standalone"] = delta.pytanie_samodzielne.strip()[:500]
    return subject, frame, new, extra
