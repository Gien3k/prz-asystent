"""Odpowiedź na pytanie: analiza pytania, wyszukiwanie, odpowiedź Bielika z cytatami, kontrole i ostrzeżenia.

Kroki:
0. w rozmowie: odpowiedź na pytanie o rocznik uzupełnia poprzednie pytanie, a pytanie uzupełniające
   („A ile to kosztuje?”) Bielik przepisuje na samodzielne;
1. analiza pytania (Bielik): dzień stanu prawnego i rocznik z treści pytania, podział pytania złożonego;
2. wyszukiwanie przepisów obowiązujących w tym dniu (dla każdego podpytania osobno, wyniki przeplatane);
3. gdy odpowiedź zależy od rocznika, którego nie podano — dopytanie, bez odpowiedzi modelu;
4. odpowiedź Bielika (JSON): przepisy z dosłownymi cytatami, ocena podstawy, tekst z odwołaniami [n];
5. kontrole odpowiedzi i jedna prośba o poprawkę, gdy coś się nie zgadza; ostrzeżenia z metadanych.
"""

from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal

from ..config import Settings
from ..llm import LLMClient, LLMError
from ..retrieval.encoders import Reranker
from ..retrieval.search import Clock, Hit, Searcher, SearchResult, expanded_query
from ..versions.store import DB_PATH
from . import hints
from . import instant as quick
from .router import canonical, preserve
from . import tools
from .checks import (PERIOD_TAG, PROGRAMME_CONFLICT, SEMESTER_LIST, Checked, Metadata, check, missing_amounts,
                     semester_missing, strip_course_rules, strip_foreign_forms, warnings)
from .clarify import (Choice, Clarification, course_clarification, form_choices, intent_clarification,
                      person_clarification, semester_clarification, speciality_choices, variant_clarification,
                      variant_switches)
from .people import (TeachersCard, asked_names, asks_person_courses, course_teachers_card, follow_up_teacher,
                     teacher_phrase, teachers_card, teachers_data, teachers_hint, teachers_summary)
from .prompt import (ComparisonDraft, Draft, Source, answer_messages, card_titles, covered, partial_string,
                     people_heading, sources)
from ..profile import Profile
from ..programs.match import mentioned_programs, other_person, programs_for, studies
from ..studia.store import Studia, krk_fetcher
from . import fees
from .question import (Period, QuestionInfo, Turn, analyze, cohort_of, compare, comparison_periods, comparison_topic,
                       adds_topic, polish_date, said, standalone)
from .faculty import (FormsCard, TopicsCard, faculty_of, forms_card, forms_data, forms_hint, missing_form,
                      programme_code, topics_card, topics_data, topics_hint)
from .studies import (EXAM_TAIL, ProgramCard, asks_course_list, asks_program, cohort_on_semester, course_question,
                      current_semester, follow_up_exams, follow_up_pronoun_course, follow_up_semester, nth_course,
                      ordinal_reference, program_card, program_summary, program_text, programme_rivals,
                      semester_request)
from .subjects import Subjects, asks_course, subject_cards, subject_hint, subject_text

Progress = Callable[[str, dict[str, Any]], None]  # (zdarzenie, dane): etap, szkic odpowiedzi

COHORT_QUESTION = (
    "Odpowiedź zależy od roku akademickiego, w którym rozpoczęły się studia (cyklu kształcenia) — na przykład "
    "wysokość opłat ustala się osobno dla każdego cyklu. Podaj, proszę, ten rok, np. „2024/2025” albo "
    "„zaczynam studia w tym roku”."
)
NO_BASIS = "W dokumentach uczelni dostępnych w systemie nie ma odpowiedzi na to pytanie."
FAILURE = "Nie udało się przygotować odpowiedzi. Spróbuj zadać pytanie jeszcze raz, krócej albo innymi słowami."
VERIFIED_HITS = 5  # ile najlepszych wyników ocenia weryfikator przed odpowiedzią
DATA_SOURCES = 6  # przepisy dla modelu przy odpowiedzi z karty danych (lista semestru, prowadzący, przedmiot)
# Odpowiedź z danych studiów albo z wyliczenia opłaty: cała odpowiedź do ANSWER_BUDGET s (szkic i poprawka modelu
# dostają resztę, co najmniej MIN_DEADLINE s), potem tekst z danych karty — odpowiedź nie czeka minutę na API.
ANSWER_BUDGET = 22.0
MIN_DEADLINE = 8.0
REPAIR_MIN = 7.0  # tyle sekund co najmniej musi zostać, żeby prosić model o poprawkę
PERIOD_LEADS = 1  # najlepszy wynik wyszukiwania każdego porównywanego okresu wskazany modelowi (drugi — np. dochód
# uprawniający do stypendium socjalnego przy pytaniu o stypendium rektora — sprowadzał odpowiedź na inne świadczenia)
# Rok kalendarzowy w pytaniu („w 2026 roku”) wyznacza dzień stanu prawnego (analiza pytania), a weryfikator ocenia
# pytanie bez niego: przepisy rzadko podają rok, a sam rok zaniża ocenę (wynagrodzenie profesora: −1,37 z rokiem,
# 3,72 bez). Rok akademicki („2025/2026”) zostaje — podają go porozumienia na dany semestr.
_YEAR = re.compile(r"\s*\b(?:(?:w|na|za|od|do)\s+)?(?:roku\s+)?(?<![/\d])(?:19|20)\d{2}(?![/\d])\s*(?:r\.|r\b|roku\b)?",
                   re.IGNORECASE)
# Odmowa z zasady 3 polecenia („w dokumentach uczelni … nie ma odpowiedzi”) i jej warianty.
_REFUSAL = re.compile(r"nie ma (?:odpowiedzi|informacji|przepis)|nie zawieraj|nie określaj|nie rozstrzygaj|"
                      r"nie odpowiadaj|nie dotycz|brak (?:informacji|przepis|odpowiedzi)|nie (?:znaleziono|znalaz)"
                      r"|nie (?:można|da się) (?:określić|ustalić|podać|wskazać|stwierdzić)",
                      re.IGNORECASE)
Kind = Literal["odpowiedz", "odmowa", "dopytanie", "blad"]


@dataclass
class Citation:
    source: Source
    quote: str | None  # potwierdzony cytat (None: przepis wskazany tylko odwołaniem w tekście)


@dataclass
class Step:
    """Krok rozumowania pokazywany w aplikacji nad odpowiedzią (zwinięty): analiza pytania, znalezione przepisy,
    szkic przed sprawdzeniem, wynik kontroli, poprawka."""

    stage: str  # analiza | wyszukiwanie | szkic | kontrola | poprawka
    title: str
    details: list[str] = field(default_factory=list)
    text: str | None = None  # szkic odpowiedzi

    def data(self) -> dict[str, Any]:
        return {"etap": self.stage, "tytul": self.title, "szczegoly": self.details, "tekst": self.text}


@dataclass
class Response:
    kind: Kind
    text: str
    question: str  # pytanie osoby pytającej
    day: date
    cohort: str | None
    asked: str = ""  # pytanie, na które system odpowiadał (uzupełnione o kontekst rozmowy)
    citations: list[Citation] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)  # wszystkie przepisy przekazane modelowi
    notes: list[str] = field(default_factory=list)  # co przyjęto (dzień, rocznik)
    warnings: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)  # niezgodności po kontrolach (diagnostyka)
    search: SearchResult | None = None
    relevance: float | None = None  # ocena weryfikatora: czy najlepsze wyniki dotyczą pytania
    seconds: dict[str, float] = field(default_factory=dict)
    periods: list[Period] = field(default_factory=list)  # pytanie porównujące okresy
    steps: list[Step] = field(default_factory=list)  # rozumowanie dla aplikacji
    program: ProgramCard | None = None  # karta „Program studiów” (magazyn programów, nie przepis)
    subjects: Subjects | None = None  # karty „Karta przedmiotu” (KRK, nie przepis)
    teachers: TeachersCard | None = None  # karta „Prowadzący” (osoby z kart przedmiotów KRK, nie przepis)
    fee: fees.FeeCase | None = None  # wyliczenie opłaty za powtarzanie (stawka, godziny z planu, kwoty)
    forms: FormsCard | None = None  # karta „Formularze” (wykaz ze stron wydziałów, nie przepis)
    topics: TopicsCard | None = None  # karta „Zagadnienia na egzamin dyplomowy” (strony wydziałów i KRK)
    cohort_from_profile: bool = False  # rocznik z profilu studiów (USOS), a nie z pytania
    profile: str | None = None  # opis profilu użytego w odpowiedzi
    choices: list[Choice] = field(default_factory=list)  # przyciski wyboru (dopytanie albo przełączenie wariantu)
    suggestions: list[Choice] = field(default_factory=list)  # podpowiedzi kolejnych pytań (z kart danych)
    related: list[Citation] = field(default_factory=list)  # przepisy poboczne („Zobacz też”), poza podstawą prawną
    instant: bool = False  # odpowiedź złożona w kodzie z danych kart (bez analizy pytania i odpowiedzi modelu)
    tool: dict[str, Any] | None = None  # karta narzędzia: kalkulator, treści kształcenia, porównanie (answering/tools)


class Assistant:
    def __init__(self, searcher: Searcher | None = None, llm: LLMClient | None = None,
                 settings: Settings | None = None, db_path: Path = DB_PATH, decompose: bool = True,
                 repairs: int = 1, metadata: Metadata | None = None) -> None:
        settings = settings or Settings()
        self.searcher = searcher or Searcher(settings=settings)
        self.llm = llm or LLMClient(settings)
        self.metadata = metadata or Metadata.load(db_path)
        self.decompose = decompose
        self.repairs = repairs
        self.verifier = (Reranker(settings.search_verifier, settings.models_dir, settings.search_verifier_device)
                         if settings.search_verifier else None)
        self.refusal_threshold = settings.refusal_threshold
        # Magazyn studiów: programy, plany i karty przedmiotów z KRK (poza indeksem wyszukiwania przepisów); brakującą
        # kartę przedmiotu pobiera w trakcie odpowiedzi.
        # Z inną bazą korpusu (testy, ewaluacja na kopii) — magazyn studiów obok niej.
        studia_db = settings.studia_db if db_path == DB_PATH else db_path.with_name(settings.studia_db.name)
        self.programs = Studia(studia_db, fetch=krk_fetcher() if settings.krk_on_demand else None)

    def ask(self, question: str, day: date | None = None, cohort: str | None = None,
            history: list[Turn] | None = None, progress: Progress | None = None,
            profile: Profile | None = None, chosen: bool = False, instant: bool = True,
            route: bool = True, probe: bool = False) -> Response:
        """Odpowiedź na pytanie według stanu prawnego na `day` (domyślnie dziś). `history`: wcześniejsze wymiany
        w rozmowie; `progress(zdarzenie, dane)`: kolejne etapy i szkic odpowiedzi dla aplikacji; `profile`: profil
        studiów z USOS (rocznik, kierunek, rola) — ostatni w kolejności po pytaniu i wyborze w aplikacji; `chosen`:
        pytanie z przycisku wyboru pod odpowiedzią (pełne pytanie — bez przepisywania z rozmowy)."""
        given = (day, cohort, profile)  # argumenty wywołania (ponowienie bez odpowiedzi natychmiastowej)
        profile = profile if profile is not None and profile.wlaczony else None
        started = time.perf_counter()
        clock = Clock()
        report = progress or (lambda event, data: None)
        selected = day or date.today()
        problems: list[str] = []
        notes: list[str] = []
        asked = question
        # Dzień zmieniony w aplikacji od poprzedniego pytania jest świadomym wyborem: okres z wcześniejszej rozmowy
        # („w semestrze zimowym 2026/2027” dopisany przy przepisywaniu pytania) nie może go nadpisać.
        new_day = bool(history) and history[-1].day is not None and history[-1].day != selected
        rewritten = False
        via_model = False  # pytanie z rozmowy przepisał model (a nie reguła w kodzie)
        # Okresy porównania z własnych słów osoby pytającej („teraz a rok wcześniej”, „w 2024 i 2025 roku”) — liczone
        # od dnia wybranego w aplikacji; przepisanie pytania w rozmowie ich nie zmienia.
        own = comparison_periods(question, selected)
        previous = [turn.question for turn in history] if history else []
        if history and not chosen:
            last = history[-1]
            if last.kind != "dopytanie" and (unclear := intent_clarification(
                    question, _last_teacher(previous), self.programs)):
                # „a u mojego współlokatora na mechanice?” po pytaniu o prowadzącego: dwie interpretacje do wyboru.
                return self._clarified(unclear, question, question, selected, cohort, clock)
            if last.kind == "dopytanie":
                # Odpowiedź na pytanie o rocznik („2024/2025”) uzupełnia poprzednie pytanie.
                cohort = cohort or cohort_of(question, selected)
                # Odpowiedź z czymś więcej niż rocznik („2024/2025, WEiI, bazy danych” — dopytanie o opłatę za
                # powtarzanie) dopisujemy do pytania; sam rocznik — pytanie bez zmian.
                extra = _CYCLE_TEXT.sub("", question).strip(" ,.;")
                asked = (f"{last.question} ({question})" if extra else last.question) if cohort \
                    else f"{last.question} {question}"
            elif follow := follow_up_semester(question, [turn.question for turn in history]):
                # „Ja jestem na 2 semestrze” po pytaniu o zajęcia semestru: to samo pytanie dla podanego semestru
                # (bez przepisywania przez model — jego wersja bywała pytaniem o przedmioty o podobnych nazwach).
                asked, rewritten = follow[0], True
            elif exams := follow_up_exams(question, previous):
                # „A z czego mam egzamin?” po liście zajęć semestru: ta sama lista z formą zaliczenia.
                asked, rewritten = exams, True
            elif teacher_follow := follow_up_teacher(question, previous, self.programs):
                # „to tylko tyle?”, „a w semestrze letnim co prowadzi?” po pytaniu o prowadzącego: ta sama osoba,
                # nowy zakres — tryb „Prowadzący” bez przepisywania przez model.
                asked, rewritten = teacher_follow, True
            elif (number := ordinal_reference(question)) is not None and (
                    picked := self._picked_course(history, question, number, profile, selected)):
                # „A kto prowadzi ten trzeci przedmiot?” po liście zajęć semestru: przedmiot z tej pozycji odpowiedzi.
                asked, rewritten = picked, True
            elif pronoun := follow_up_pronoun_course(question, previous):
                # „Ile zapłacę, jak go nie zdam?” po pytaniu o przedmiot z rozmowy: pytanie o ten przedmiot.
                asked, rewritten = pronoun, True
            elif self_contained(question, self.programs):
                # Nowy temat z własnym kierunkiem albo osobą („A jakie ma zajęcia mój współlokator z MiBM 2 semestr
                # studia magisterskie?”): bez przepisywania — model doklejał nazwisko prowadzącego z rozmowy.
                pass
            else:
                try:
                    asked = standalone(self.llm, question, history, new_day)
                    rewritten = via_model = asked != question
                except LLMError as error:
                    problems.append(f"uzupełnienie pytania z rozmowy nie powiodło się: {error}")
                if rewritten and borrowed_person(asked, question):
                    asked, rewritten = question, False  # pytanie o plan zajęć bez osoby z wcześniejszej rozmowy
                changed = rewritten and own and comparison_periods(asked, selected) != own
                if changed and not adds_topic(asked, question):
                    # Przepisanie zmieniło tylko porównywane okresy („w 2024 i 2025 roku” → „w roku akademickim
                    # 2024/2025 w porównaniu do 2023/2024”): zostaje brzmienie osoby pytającej. Gdy dodało treść
                    # z rozmowy („stypendium” → „stypendium rektora”), zostaje przepisane — okresy i tak z jej słów.
                    asked, rewritten = question, False
        report("etap", {"nazwa": "analiza"})
        # Pytanie proste o dane studiów (lista semestru, prowadzący, zagadnienia, formularz, opłata z planu): bez
        # analizy przez model; gdy karta danych nie odpowie sama, całość powtarzamy zwykłą drogą (`instant=False`).
        wants_tool = instant and not own and (tools.asks_fail(asked) or tools.asks_compare(asked)
                                              or tools.asks_content(asked))
        fast = instant and not own and not concept_pair(asked) and (quick.candidate(asked) or wants_tool)

        def slow() -> Response:
            if probe:  # sprawdzenie postaci kanonicznej: bez karty danych nie ma odpowiedzi
                return None  # type: ignore[return-value]
            return self.ask(question, given[0], given[1], history, progress, given[2], chosen, instant=False,
                            route=route)

        # O intencji decyduje model, nie wzorce: przepisuje pytanie na postać kanoniczną („jakie miałem zajęcia…” →
        # „Jakie zajęcia są na 1 semestrze…?”), którą kod obsługuje pewnie, albo uznaje je za pytanie o przepisy
        # (wtedy wzorce nie mogą go przechwycić: „Ile wynosi stypendium rektora w tym semestrze?” to nie plan zajęć).
        # Wzorce decydują same tylko bez modelu: w testach z atrapą, po błędzie albo przekroczeniu czasu, przy pytaniu
        # z przycisku i przy kontynuacji rozmowy przepisanej regułą w kodzie (te są już w postaci kanonicznej).
        routing = None
        legal_only = False
        coded = rewritten and not via_model
        if route and isinstance(self.llm, LLMClient) and not probe and not chosen and not own and not coded:
            routing = _ROUTER_POOL.submit(canonical, self.llm, asked)

        def routed() -> Response | None:
            """Odpowiedź z postaci kanonicznej; None — pytanie o przepisy albo postać kanoniczna bez danych."""
            nonlocal legal_only
            decision = routing.result() if routing is not None else None
            if decision is None:
                return None
            kind, canon = decision
            if canon is None:
                legal_only = True
                return None
            canon = preserve(asked, canon, self.programs)  # parametry z pytania muszą przetrwać przepisanie
            if canon is None or canon == asked:
                return None
            alt = self.ask(canon, given[0], given[1], history, progress, given[2], chosen=True, route=False, probe=True)
            if alt is None or not (alt.kind == "odpowiedz" or alt.choices):
                return None
            alt.question = question
            alt.notes.insert(0, f"Pytanie rozumiane jako: „{canon}”.")
            alt.steps.insert(0, Step("analiza", "Rozumienie pytania", [
                f"Pytanie o dane studiów ({kind.replace('_', ' ')}) — rozumiane jako: „{canon}”."]))
            return alt

        if fast and routing is not None:
            # Wzorce widzą pytanie o dane: zanim odpowiedzą, czekamy na rozumienie modelu (ok. 2 s).
            if (alt := routed()) is not None:
                return alt
            if legal_only:
                fast = wants_tool = False

        try:
            info = QuestionInfo(cohort=quick.cycle_in(asked)) if fast else analyze(self.llm, asked, selected)
            if new_day and rewritten and info.moment and not said(info.moment, question):
                # Model mimo polecenia przeniósł okres z rozmowy: odpowiadamy na pytanie w brzmieniu osoby pytającej.
                asked = question
                info = analyze(self.llm, asked, selected)
        except LLMError as error:  # bez analizy: dzień z aplikacji, bez rocznika i podziału pytania
            info = QuestionInfo()
            problems.append(f"analiza pytania nie powiodła się: {error}")
        if routing is not None and not legal_only and (alt := routed()) is not None:
            return alt
        if own and info.periods != own:
            compare(info, own)  # przepisanie zgubiło albo zmieniło okresy z pytania (albo analiza się nie udała)
        if asked != question:
            notes.append(f"Pytanie rozumiane jako: „{asked}”.")
        clock.lap("analiza")
        day, cohort = info.day or selected, cohort or info.cohort
        explicit_cycle = bool(cohort)  # rocznik z pytania albo wybrany w aplikacji (nie z profilu)
        logged = profile is not None
        # Pytanie o inną osobę („mój współlokator z MiBM”): profil osoby pytającej (kierunek, stopień, forma, rocznik,
        # semestr, specjalność) w ogóle nie wchodzi do odpowiedzi.
        if other_person(asked) and profile is not None:
            profile = None
            notes.append("Pytanie dotyczy innej osoby — bez Twojego profilu studiów (USOS): kierunek, stopień, forma, "
                         "rocznik i semestr tylko z pytania.")
        cohort_from_profile = False
        if not cohort and profile is not None and profile.cycle:
            # Rocznik z profilu USOS: najniższe pierwszeństwo (po pytaniu i wyborze w aplikacji).
            cohort, cohort_from_profile = profile.cycle, True
            notes.append(f"Rocznik (cykl kształcenia) {cohort} — z Twojego profilu studiów (USOS).")
        mine = profile.studies() if profile is not None else None
        found_studies = studies(asked, self.programs, mine, cohort)
        # Wydział osoby pytającej (pytanie, kierunek, profil): dokumenty innych wydziałów schodzą niżej w wynikach,
        # a formularze są z jego strony.
        faculty = faculty_of(asked, found_studies, self.programs)
        if wants_tool and (made := tools.answer(asked, self.programs, self.searcher.catalog, found_studies, day)):
            # Kalkulator „jeśli nie zdam”, treści kształcenia, porównanie specjalności: karta i tekst z danych.
            listed = [Source(number, Hit(entry, 0.0, "narzędzie", required=True),
                             self.searcher.catalog.titles.get(entry.work, entry.work))
                      for number, entry in enumerate(made.entries, start=1)]
            response = Response("odpowiedz", made.text, question, day, cohort, asked=asked, notes=notes + info.notes,
                                problems=problems, sources=listed, tool=made.data, instant=True,
                                citations=[Citation(source, None) for source in listed],
                                cohort_from_profile=cohort_from_profile,
                                profile=profile.describe() if profile is not None else None,
                                steps=[Step("analiza", "Odpowiedź z danych", ["Narzędzie z danych studiów i przepisów — "
                                                                              "bez modelu językowego."])])
            if made.data["rodzaj"] == "tresci" and found_studies.name:
                response.subjects = subject_cards(asked, self.programs, found_studies, fetch=False)
            if listed:
                response.warnings = warnings(listed, day, cohort, self.metadata, self.searcher.catalog)
            response.seconds = clock.laps
            return response
        if wants_tool and not quick.candidate(asked):
            return slow()  # narzędzie nie ma danych dla tego pytania — zwykła droga (z analizą pytania)
        fee: fees.FeeCase | None = None
        if fees.asks_repeat_fee(asked):
            fee = fees.fee_case(asked, self.searcher.catalog, self.programs, found_studies)
        card: ProgramCard | None = None
        # „Jakie przedmioty prowadzi dr Strzałka (w tym semestrze)?” — osoba z kart przedmiotów: przed listą semestru
        # osoby pytającej („w tym semestrze” dotyczy wtedy zajęć prowadzącego) i przed dopasowaniem przedmiotu po nazwie.
        teachers: TeachersCard | None = None
        if fee is None:
            teachers = teachers_card(asked, self.programs, found_studies, day)
        if teachers is not None and (who := person_clarification(asked, teachers.ambiguous)):
            return self._clarified(who, question, asked, day, cohort, clock, notes)
        # „Jakie mam przedmioty w tym semestrze?”, „jakie zajęcia są na 2 semestrze?” — pełna lista semestru: numer
        # z pytania, a bez niego bieżący semestr z profilu (USOS, „Twoje studia”) albo z rocznika i kalendarza USOS.
        semester, semester_source = None, None
        # Pytanie uznane przez model za pytanie o przepisy nie dostaje listy zajęć semestru („…w tym semestrze?”).
        wants_semester, asked_number = (semester_request(asked) if teachers is None and not legal_only
                                        else (False, None))
        # „Jakie przedmioty prowadzi dr X?” to pytanie o osobę, nie o listę przedmiotów programu.
        listing = (asks_program(asked) or (asks_course_list(asked) and not legal_only)) and teachers is None
        if found_studies.name and not found_studies.from_profile and fee is None and teachers is None:
            # Kierunek spoza profilu (inna osoba, inny kierunek, brak profilu): wariantu (wydział, stopień) nie
            # zgadujemy ani nie bierzemy z profilu — dopytanie z przyciskami.
            # Lista zajęć semestru albo przedmiotów — dopytanie; pytanie o parametr kierunku albo o przedmiot —
            # odpowiedź dla wariantu przyjętego domyślnie z przełącznikami pod nią (variant_switches).
            if wants_semester or asks_course_list(asked):
                variant = variant_clarification(asked, found_studies, self.programs, profile_used=logged)
                if variant is not None:
                    return self._clarified(variant, question, asked, day, cohort, clock, notes)
            if wants_semester and not asked_number and not explicit_cycle:
                rows = programs_for(found_studies, self.programs)
                row = next((row for row in rows if row.form == "stacjonarne"), rows[0]) if rows else None
                if row is not None and (which := semester_clarification(asked, row)):
                    return self._clarified(which, question, asked, day, cohort, clock, notes)
        derived_cycle = False
        if wants_semester and asked_number and found_studies.name and not found_studies.cycle:
            # Semestr bez rocznika (inna osoba, brak profilu): rocznik, który jest teraz na tym semestrze.
            if on := cohort_on_semester(found_studies, self.programs, asked_number, day):
                found_studies, derived_cycle = replace(found_studies, cycle=on), True
                notes.append(f"Rocznik {on} — ten rocznik jest teraz na {asked_number}. semestrze albo najbliżej niego "
                             "(pytanie nie podaje rocznika).")
        if wants_semester and found_studies.name:
            semester, semester_source = ((asked_number, "pytanie") if asked_number
                                         else current_semester(found_studies, self.programs, day))
        if listing or (fee is not None and fee.program is not None) or wants_semester:
            card = program_card(asked, self.programs, found_studies,
                                [course for course, _ in fee.courses] if fee is not None and fee.courses else None,
                                semester=semester, semester_list=wants_semester, semester_source=semester_source)
            if card is not None and derived_cycle:
                card.assumed_cycle = True  # rocznik wyliczony, nie podany — karta i model to zaznaczają
        if card is not None and card.semester_unknown and (which := semester_clarification(asked, card.program)):
            # Semestru osoby nie da się ustalić (brak rocznika albo studia poza planem): przyciski z semestrami.
            which.text = ("Nie mogę ustalić Twojego bieżącego semestru (brak rocznika albo studia poza planem). "
                          + which.text.split("? ", 1)[-1] + " Wybierz semestr albo ustaw go w „Twoje studia”.")
            return self._clarified(which, question, asked, day, cohort, clock, notes, program=card)
        forms = (forms_card(asked, self.programs, faculty, programme_code(found_studies, self.programs),
                            found_studies.level) if fee is None and teachers is None else None)
        topics = topics_card(asked, self.programs, found_studies) if fee is None and teachers is None else None
        subjects: Subjects | None = None
        # Lista przedmiotów programu na karcie („jakie przedmioty są w programie…”) wyklucza wyszukiwanie w kartach:
        # dwie wskazówki naraz (lista i „który przedmiot uczy…”) kończyły się odpowiedzią w stylu odmowy.
        listed_courses = card is not None and bool(card.courses) and asks_course_list(asked)
        if fee is None and forms is None and topics is None and not wants_semester and not listed_courses \
                and teachers is None and asks_course(asked):
            subjects = subject_cards(asked, self.programs, found_studies)
            if subjects is not None and subjects.ambiguous and subjects.program is not None and (
                    which := course_clarification(asked, subjects.ambiguous, subjects.program.name)):
                return self._clarified(which, question, asked, day, cohort, clock, notes)
        if teachers is None and subjects is None and fee is None and forms is None and topics is None \
                and not wants_semester and not found_studies.name:
            # „Kto prowadzi historię matematyki?” bez kierunku w pytaniu i profilu: karty o tej nazwie z kierunków.
            teachers = course_teachers_card(asked, self.programs, found_studies)
        if not info.periods and self.decompose and (pair := concept_pair(asked)):
            info.subquestions = []  # zamiast podziału z analizy: każde z porównywanych pojęć osobno
            info.notes.append(f"Porównanie pojęć: „{pair[0]}” i „{pair[1]}” — każde wyszukuję osobno.")
        steps: list[Step] = []

        def step(stage: str, title: str, details: list[str], text: str | None = None) -> None:
            steps.append(Step(stage, title, [detail for detail in details if detail], text))
            report("krok", steps[-1].data())

        step("analiza", "Analiza pytania", _analysis_details(notes + info.notes, info, day, cohort, problems))
        if fee is not None and fees.asks_amount(asked) and not fee.cycle:
            # Pytanie o kwotę za powtarzanie bez rocznika: dopytanie o wszystko, czego brakuje, za jednym razem.
            response = Response("dopytanie", fees.fee_question(fee), question, day, cohort, asked=asked,
                                notes=notes + info.notes, problems=problems, steps=steps, periods=info.periods,
                                fee=fee)
            response.seconds = clock.laps
            return response
        if probe and not any(item is not None for item in (card, subjects, forms, topics, teachers)) and not (
                fee is not None and fee.expected and fee.rate):
            return None  # type: ignore[return-value]  # postać kanoniczna bez danych — pytanie idzie zwykłą drogą
        # Metryczka programu raz w rozmowie: poprzednia odpowiedź dotyczyła już tego kierunku.
        repeat = bool(history) and card is not None and card.program.name in (history[-1].answer or "")
        ready = None
        if fast:
            ready = (quick.instant(asked, card, teachers, subjects, forms, topics, repeat,
                                   own=found_studies.from_profile) if fee is None else None)
            if ready is None and not (fee is not None and fee.expected and fee.rate):
                return slow()
        elif any(item is not None for item in (card, subjects, forms, topics, teachers)):
            # Karty danych od razu do aplikacji — zanim model napisze tekst.
            report("karty", {"odpowiedz": Response("odpowiedz", "", question, day, cohort, asked=asked, program=card,
                                                   subjects=subjects, forms=forms, topics=topics, teachers=teachers)})
        report("etap", {"nazwa": "wyszukiwanie", "dzien": polish_date(day), "okresy": len(info.periods)})
        # Rocznik wyliczony z semestru innej osoby — także dla przepisów zależnych od cyklu.
        searched_cohort = cohort or (found_studies.cycle if derived_cycle else None)
        if ready is not None:  # odpowiedź z samych danych: bez wyszukiwania przepisów
            result, by_period = SearchResult(asked, day, searched_cohort, [], [], [], [], [], None, {},
                                             faculty=faculty), []
        else:
            result, by_period = self._search(asked, info, day, searched_cohort,
                                             profile.group if profile is not None else None, faculty)
        clock.lap("wyszukiwanie")
        response = Response("odpowiedz", "", question, day, cohort, asked=asked, notes=notes + info.notes,
                            problems=problems, search=result, periods=info.periods, steps=steps, program=card,
                            subjects=subjects, forms=forms, topics=topics, teachers=teachers, fee=fee,
                            cohort_from_profile=cohort_from_profile,
                            profile=profile.describe() if profile is not None else None)
        if card is not None and card.semester and card.plan is not None:
            # Lista semestru bez wybranej specjalności — przyciski specjalności; forma przyjęta domyślnie (kierunek
            # spoza profilu) — przełącznik formy.
            if not card.plan.complete and not card.block:
                response.choices += speciality_choices(asked, card.program)
            if not found_studies.from_profile:
                response.choices += form_choices(asked, found_studies, self.programs, card.program)
        elif found_studies.name and not found_studies.from_profile and fee is None and teachers is None:
            # Program przyjęty domyślnie (pytanie o parametr kierunku albo o przedmiot bez wydziału czy stopnia):
            # przełączniki na pozostałe warianty kierunku.
            shown = card.program if card is not None else (subjects.cards[0].program if subjects is not None
                                                           and subjects.cards else None)
            if shown is not None:
                response.choices += variant_switches(asked, found_studies, self.programs, shown)
        response.suggestions = quick.suggestions(asked, card, teachers, subjects, own=found_studies.from_profile)
        if ready is not None:
            step("wyszukiwanie", "Odpowiedź z danych", ["Pytanie o dane z magazynu studiów — odpowiedź złożona z karty "
                                                        "poniżej, bez modelu językowego."])
            response.text, response.instant, response.seconds = ready, True, clock.laps
            return response
        # Odpowiedź z danych studiów (plan semestru, karta przedmiotu, prowadzący, formularze, zagadnienia) nie czeka
        # na rocznik: przepisy zależne od cyklu (np. opłaty) nie są jej treścią — dopytanie tylko przy opłatach.
        data_answer = fee is None and any(item is not None for item in (card, subjects, forms, topics, teachers))
        if result.needs_cohort and not data_answer:
            step("wyszukiwanie", "Wyszukiwanie przepisów", [
                "Przepisy różnią się zależnie od cyklu kształcenia, a pytanie go nie podaje — potrzebny rocznik."])
            text = fees.fee_question(fee) if fee is not None and fees.asks_amount(asked) else COHORT_QUESTION
            response.kind, response.text, response.seconds = "dopytanie", text, clock.laps
            return response
        self._add_income_table(asked, result, day)
        if fee is not None:
            self._add_fee_rules(fee, result, day)
        # Odpowiedź z karty danych (lista zajęć semestru, prowadzący, karta przedmiotu, zagadnienia): model dostaje
        # tylko kilka najlepszych przepisów — 38–77 przepisów obok karty wydłużało odpowiedź ponad 25 s.
        from_card = fee is None and (teachers is not None or subjects is not None or topics is not None
                                     or (card is not None and (card.semester is not None or card.semester_unknown)))
        listed = sources(replace(result, hits=result.hits[:DATA_SOURCES],
                                 context=[hit for hit in result.context if hit.required]) if from_card else result,
                         self.searcher.catalog.titles)
        response.sources = listed
        if fast:  # opłata za powtarzanie wyliczona z planu i stawki: tekst i przepisy z kodu
            made = quick.fee_answer(fee, listed) if fee is not None else None
            if made is None:
                return slow()
            by_listed = {source.number: source for source in listed}
            response.text, response.instant = made[0], True
            response.citations = [Citation(by_listed[number], None) for number in made[1]]
            response.warnings = warnings([c.source for c in response.citations], day, cohort, self.metadata,
                                         self.searcher.catalog)
            step("wyszukiwanie", "Wyliczenie opłaty", ["Kwota wyliczona z planu studiów i stawki godzinowej — bez "
                                                       "modelu językowego."])
            response.seconds = clock.laps
            return response
        groups = getattr(self.searcher, "groups", None)  # grupy osób dzieł (corpus/grupy.yaml)
        targeted = (hints.targeted(asked, listed, result, groups.of_work if groups else {}) if not info.periods
                    else [])
        # Profil bez semestru (etapu z USOS ani wyboru w „Twoje studia”): bieżący semestr z rocznika i kalendarza
        # semestrów USOS, z semestrem rozpoczęcia (studia II stopnia od lutego).
        current = None
        if mine is not None and not mine.semester and mine.cycle:
            current = current_semester(studies("", self.programs, mine), self.programs, day)[0]
        # Inne kierunki niż kierunek karty: odpowiedź nie może im przypisać zajęć z karty (kontrola sprzeczności).
        rivals = (programme_rivals(card.program, self.programs.names, mentioned_programs(asked, self.programs))
                  if card is not None else [])
        targeted += _study_hints(profile, fee, card, listed, subjects, current, rivals, exams=EXAM_TAIL in asked)
        targeted += _faculty_hints(forms, topics, listed, faculty)
        if teachers is not None:
            targeted.append(teachers_hint(teachers))
        leads = _period_leads(info.periods, by_period, listed)
        if self.verifier is not None and result.hits:
            passages = [self.searcher.passage(hit.entry) for hit in result.hits[:VERIFIED_HITS]]
            # Jak w wyszukiwaniu („dziekanka” → „urlop od zajęć”), ale bez roku kalendarzowego; w pytaniu
            # porównawczym sam temat — okresy wyznaczyły już wyszukiwanie.
            plain = comparison_topic(asked) if info.periods else _YEAR.sub("", asked)
            query = expanded_query(plain, result.expansions)
            response.relevance = round(float(self.verifier.scores(query, passages).max()), 2)
            clock.lap("weryfikacja")
            # Weryfikator zaniża ocenę długich tabel liczb: tabela opłat dla rocznika osoby pytającej wśród
            # najlepszych wyników oznacza pytanie o opłaty, więc o braku podstawy decyduje wtedy model.
            fee_table = any(hit.entry.cycle for hit in result.hits[:VERIFIED_HITS])
            # Wyliczenie opłaty i karta programu same odpowiadają na pytanie — bez odmowy przed modelem.
            computed = any(item is not None for item in (fee, card, subjects, forms, topics, teachers))
            # Słowo potoczne ze słownika („obiegówka”) zamienione na nazwę z tytułu aktu, z którego są najlepsze wyniki
            # („Elektroniczna karta obiegowa …”): wyszukiwanie trafiło w temat, a weryfikator zaniża ocenę takich par.
            named = _glossary_work(result, self.searcher.catalog.titles)
            if response.relevance < self.refusal_threshold and not fee_table and not computed and not named:
                step("wyszukiwanie", "Wyszukiwanie przepisów", self._search_details(listed, leads, info, response.relevance)
                     + ["Żaden z najlepiej dopasowanych przepisów nie dotyczy pytania — bez odpowiedzi modelu."])
                response.kind, response.text, response.seconds = "odmowa", NO_BASIS, clock.laps
                return response
        step("wyszukiwanie", "Wyszukiwanie przepisów", self._search_details(listed, leads, info, response.relevance))
        report("etap", {"nazwa": "odpowiedz", "przepisy": len(listed)})
        # Liczby z okresów (lata, daty początku i końca semestrów) mogą paść w odpowiedzi porównawczej.
        context = " ".join([asked, polish_date(day), cohort or "", *(
            f"{period.label} {polish_date(period.start)} {polish_date(period.end - timedelta(days=1))}"
            for period in info.periods)])
        # Liczby wyliczone w kodzie (opłata, stawki) i z programu studiów: odpowiedź może je podać, choć nie ma ich
        # w treści cytowanych przepisów.
        if fee is not None:
            # Średniki: ze spacjami „45 630 945” to dla kontroli jedna liczba z separatorem tysięcy (45630945).
            context += " " + "; ".join(sorted(fee.allowed))
        if card is not None:
            context += " " + program_text(card)
        if subjects is not None:
            context += " " + subject_text(subjects)
        if teachers is not None:
            context += " " + teachers_data(teachers)
        if forms is not None:
            context += " " + forms_data(forms)
        if topics is not None:
            context += " " + topics_data(topics)
        # Odpowiedź z danych studiów albo wyliczenia opłaty ma limit czasu: po nim — tekst z danych karty (bez modelu).
        fallback = _fallback_text(card, teachers, subjects, forms, topics, fee, asked, repeat)
        deadline = max(MIN_DEADLINE, ANSWER_BUDGET - (time.perf_counter() - started)) if fallback else None
        try:
            messages = answer_messages(asked, day, cohort, listed, info.periods, leads,
                                       [hint.text for hint in targeted])
            draft, checked = self._draft(messages, listed, context, progress,
                                         ComparisonDraft if info.periods else Draft, step, leads, targeted,
                                         deadline=deadline)
        except LLMError as error:
            if fallback:
                response.text, response.seconds = fallback, clock.laps
                response.problems.append(f"odpowiedź modelu nie zmieściła się w czasie ({error}) — tekst z danych "
                                         "karty")
                step("kontrola", "Odpowiedź z danych", ["Model nie odpowiedział w wyznaczonym czasie — odpowiedź "
                                                        "z danych karty poniżej."])
                return response
            response.kind, response.text, response.seconds = "blad", FAILURE, clock.laps
            response.problems.append(f"odpowiedź modelu nie powiodła się: {error}")
            return response
        clock.lap("odpowiedz")
        for hint in targeted:
            if hint.kind == "przedmiot":
                # Zasada regulaminowa bez podstawy, która przetrwała poprawkę („jeden termin poprawkowy”), wypada.
                checked.text, removed = strip_course_rules(checked.text, hint)
                checked.notes += [f"usunięto zdanie bez podstawy w karcie przedmiotu: „{sentence}”"
                                  for sentence in removed]
                checked.to_repair = [problem for problem in checked.to_repair
                                     if not any(sentence[:40] in problem for sentence in removed)]
            elif hint.kind == "oplata" and fee is not None and missing_amounts(checked.text, hint):
                # Model pominął wyliczoną kwotę także po poprawce: wyliczenie systemu na końcu odpowiedzi.
                checked.text = checked.text.rstrip() + f" Wyliczenie systemu: {'; '.join(fees.calculation(fee))}."
                checked.notes.append("dopisano wyliczenie opłaty pominięte w odpowiedzi modelu")
                checked.to_repair = [problem for problem in checked.to_repair
                                     if not problem.startswith("podaj kwotę wyliczoną")]
            elif hint.kind == "program" and hint.expected and card is not None and (
                    missing := semester_missing(checked.text, hint)):
                if len(missing) * 2 >= len(hint.expected):
                    # Odpowiedź pomija co najmniej połowę przedmiotów wspólnych semestru (np. odsyła do programu
                    # studiów zamiast je wymienić): zamiast niej lista z danych karty — bez drugiej odpowiedzi modelu.
                    checked.text = program_summary(card, exams=EXAM_TAIL in asked)
                    checked.citations = {}
                    checked.notes.append(f"odpowiedź modelu pomijała {len(missing)} z {len(hint.expected)} przedmiotów "
                                         "semestru — tekst z danych karty")
                else:
                    # Model pominął część przedmiotów semestru: pełna lista jest w tabeli karty.
                    checked.text = (checked.text.rstrip() + f" Pełna lista przedmiotów obowiązkowych semestru "
                                    f"{card.semester} ({len(card.courses)} przedmiotów) jest w tabeli „Program studiów” "
                                    "poniżej.")
                    checked.notes.append("dopisano odesłanie do pełnej listy przedmiotów semestru")
                checked.to_repair = [problem for problem in checked.to_repair
                                     if not problem.startswith(SEMESTER_LIST)]
            elif hint.kind == "formularz" and forms is not None:
                # Formularz spoza wykazu, który przetrwał poprawkę („wniosek o dopuszczenie do obrony” przy pytaniu
                # o urlop), wypada; bez nazwy z wykazu — nazwa na końcu (link na karcie „Formularze”).
                checked.text, removed = strip_foreign_forms(checked.text, hint)
                checked.notes += [f"usunięto zdanie z formularzem spoza wykazu: „{sentence}”" for sentence in removed]
                checked.to_repair = [problem for problem in checked.to_repair
                                     if "inny formularz niż w wykazie" not in problem]
                if title := missing_form(checked.text, forms):
                    where = (f"na stronie {forms.faculty}" if forms.faculty
                             else "na stronie „do pobrania” Twojego wydziału")
                    checked.text = checked.text.rstrip() + f" Formularz: „{title}” — do pobrania {where} (link poniżej)."
                    checked.notes.append("dopisano nazwę formularza pominiętą w odpowiedzi modelu")
                    checked.to_repair = [problem for problem in checked.to_repair
                                         if not problem.startswith("podaj dokładną nazwę formularza")]
        if card is not None and any(problem.startswith(PROGRAMME_CONFLICT) for problem in checked.to_repair):
            # Błąd krytyczny: odpowiedź przypisuje zajęcia z karty innemu kierunkowi także po poprawce — zamiast niej
            # odpowiedź z danych karty (bez modelu).
            checked.text = program_summary(card)
            checked.notes.append("zablokowano odpowiedź modelu ze sprzeczną nazwą kierunku — tekst z danych karty")
            checked.to_repair = [problem for problem in checked.to_repair if not problem.startswith(PROGRAMME_CONFLICT)
                                 and not problem.startswith(SEMESTER_LIST)]
            checked.citations = {}
        by_number = {source.number: source for source in listed}
        response.citations = [Citation(by_number[number], quote) for number, quote in checked.citations.items()]
        response.problems += checked.to_repair + checked.notes
        # Model myli czasem „podstawa: brak” z odpowiedzią przeczącą („Nie, skargi anonimowe nie są rozpatrywane” —
        # z potwierdzonym cytatem). Odmową jest dopiero „brak” bez cytatów albo z tekstem odmowy.
        refused = draft.podstawa == "brak" and (not response.citations or _REFUSAL.search(checked.text))
        data_cards = any(item is not None for item in (card, subjects, forms, topics, teachers))
        if data_cards and not response.citations:
            # Odpowiedź z danych magazynu studiów (osobne karty w aplikacji), bez przepisu — nigdy odmowa (aplikacja
            # dopisywała do niej opis zakresu asystenta). Tekst modelu, który mimo kart odmawia („przepisy nie
            # zawierają informacji…”), zastępuje odpowiedź z danych karty.
            refused = False
            response.text = checked.text
            if _REFUSAL.search(_first_sentence(checked.text)) and (summary := _card_summary(card, teachers)):
                response.text = summary
                response.problems.append("odpowiedź modelu była odmową mimo danych na karcie — tekst z danych karty")
        elif (refused or not response.citations) and not data_cards:
            response.kind, response.text, response.citations = "odmowa", checked.text.strip() or NO_BASIS, []
        else:
            response.text = checked.text
            response.warnings = warnings([c.source for c in response.citations], day, cohort, self.metadata,
                                         self.searcher.catalog)
            if any("liczby" in problem for problem in checked.to_repair):
                response.warnings.append("Nie wszystkie liczby z odpowiedzi udało się potwierdzić w cytowanych "
                                         "przepisach — sprawdź je w brzmieniu przepisów poniżej.")
            if any("tabeli opłat" in problem for problem in checked.to_repair):
                # Poprawka nie usunęła kwoty z innego kierunku (albo kolumny z kreską).
                response.warnings.append("Kierunku z pytania nie ma w cytowanej tabeli opłat na tym poziomie albo w tej "
                                         "formie studiów — kwota w odpowiedzi może dotyczyć innego kierunku. Sprawdź "
                                         "tabelę w podstawie prawnej.")
        response.citations, response.related = split_related(response.citations, result.hits + result.context)
        response.seconds = clock.laps
        return response

    def _picked_course(self, history: list[Turn], question: str, number: int, profile: Profile | None,
                       day: date) -> str | None:
        """Pytanie o przedmiot z pozycji `number` listy zajęć semestru z ostatnich wymian (kolejność jak w odpowiedzi)."""
        for turn in reversed(history[-3:]):
            if turn.kind == "dopytanie" or not semester_request(turn.question)[0]:
                continue
            own = None if other_person(turn.question) or profile is None or not profile.wlaczony else profile
            found = studies(turn.question, self.programs, own.studies() if own is not None else None,
                            own.cycle if own is not None else None)
            if not found.name:
                return None
            wanted = semester_request(turn.question)[1]
            semester = wanted or current_semester(found, self.programs, day)[0]
            card = program_card(turn.question, self.programs, found, semester=semester, semester_list=True)
            if card is None or not card.semester:
                return None
            course = nth_course(turn.answer, card.courses + card.options, number)
            if course is None:
                return None
            return course_question(question, course.name, None if found.from_profile else card.program.name)
        return None

    def _clarified(self, clarification: Clarification, question: str, asked: str, day: date, cohort: str | None,
                   clock: Clock, notes: list[str] | None = None, program: ProgramCard | None = None) -> Response:
        """Dopytanie z przyciskami wyboru (bez wyszukiwania i odpowiedzi modelu)."""
        notes = list(notes or [])
        if asked != question and not any(note.startswith("Pytanie rozumiane") for note in notes):
            notes.append(f"Pytanie rozumiane jako: „{asked}”.")
        steps = [Step("analiza", "Analiza pytania", notes + [f"Brakuje parametru, od którego zależy odpowiedź "
                                                             f"({clarification.reason}) — dopytanie zamiast zgadywania."])]
        response = Response("dopytanie", clarification.text, question, day, cohort, asked=asked, notes=notes,
                            steps=steps, program=program, choices=clarification.choices)
        response.seconds = clock.laps
        return response

    def _draft(self, messages: list[dict[str, str]], listed: list[Source], context: str,
               progress: Progress | None = None, schema: type[Draft] = Draft,
               step: Callable[..., None] | None = None,
               leads: list[tuple[Period, list[Source]]] | None = None,
               targeted: list[hints.Hint] | None = None, deadline: float | None = None) -> tuple[Draft, Checked]:
        """Odpowiedź modelu po kontrolach; przy problemach jedna prośba o poprawkę (zostaje lepsza wersja).
        Z `progress` pierwsza wersja płynie na bieżąco jako szkic dla aplikacji; `step` zapisuje kroki rozumowania
        (szkic przed sprawdzeniem, wynik kontroli, poprawka). `deadline`: czas na szkic i poprawkę w sekundach (szkic
        po czasie — LLMError; na poprawkę za mało czasu — zostaje szkic)."""
        step = step or (lambda *args, **kwargs: None)
        started = time.perf_counter()
        options = {"deadline": deadline} if deadline is not None else {}
        draft = self.llm.structured(messages, schema, max_tokens=1600,
                                    on_text=_draft_stream(progress) if progress else None, **options)
        step("szkic", "Szkic odpowiedzi", [], _MARKERS.sub("", PERIOD_TAG.sub("", draft.odpowiedz)).strip())
        if progress:
            progress("etap", {"nazwa": "sprawdzanie"})
        checked = check(draft, listed, context, leads, targeted)
        step("kontrola", "Sprawdzenie cytatów i liczb", _check_details(checked, listed))
        for _ in range(self.repairs):
            # Same braki na liście zajęć semestru nie warte drugiej odpowiedzi modelu (kilkanaście sekund): pełną listę
            # pokazuje tabela karty, a odpowiedź dostaje do niej odesłanie (pętla wskazówek w `ask`).
            if not [problem for problem in checked.to_repair if not problem.startswith(SEMESTER_LIST)]:
                break
            left = None if deadline is None else deadline - (time.perf_counter() - started)
            if left is not None and left < REPAIR_MIN:
                step("poprawka", "Poprawka", ["Bez prośby o poprawkę — za mało czasu na drugą odpowiedź modelu."])
                break
            if progress:
                progress("etap", {"nazwa": "poprawka"})
            retry = [*messages, {"role": "assistant", "content": draft.model_dump_json()},
                     {"role": "user", "content": _repair_request(checked)}]
            try:
                repaired = self.llm.structured(retry, schema, max_tokens=1600,
                                               **({"deadline": left} if left is not None else {}))
            except LLMError:
                step("poprawka", "Poprawka", ["Prośba o poprawkę nie powiodła się — została pierwsza wersja."])
                break
            rechecked = check(repaired, listed, context, leads, targeted)
            if _better(rechecked, checked):
                left = len(rechecked.to_repair)
                step("poprawka", "Poprawka", ["Model poprawił odpowiedź; przyjęto poprawioną wersję."
                                              + (f" Nadal do sprawdzenia: {left}." if left else "")])
                draft, checked = repaired, rechecked
            else:
                step("poprawka", "Poprawka", ["Poprawiona wersja nie była lepsza — została pierwsza."])
        return draft, checked

    def _add_income_table(self, question: str, result: SearchResult, day: date) -> None:
        """Pytanie o stypendium socjalne z kwotą dochodu („dochód 1800 zł na osobę”): tabela progów dochodu
        z porozumienia obowiązującego w tym dniu trafia do przepisów dla modelu, jeśli wyszukiwanie jej nie znalazło —
        z niej kod wylicza kwotę stypendium (answering/hints.py)."""
        if not hints.asks_income(question):
            return
        if any(hints.brackets(hit.entry.text) for hit in result.hits + result.context):
            return
        catalog = self.searcher.catalog
        allowed = catalog.in_force(day)
        tables = [entry for index, entry in enumerate(catalog.entries)
                  if allowed[index] and entry.work == "swiadczenia-ustalenia" and hints.brackets(entry.text)]
        if tables:
            latest = max(tables, key=lambda entry: entry.valid_from or date.min)
            result.context.append(Hit(latest, 0.0, "tabela progów dochodu", required=True))

    def _search(self, question: str, info: QuestionInfo, day: date, cohort: str | None,
                group: str | None = None, faculty: str | None = None) -> tuple[SearchResult, list[list[Hit]]]:
        """Wyniki wyszukiwania i — przy pytaniu porównawczym — najlepsze wyniki każdego okresu (po kolei). `group`:
        grupa osób z profilu studiów (gdy pytanie jej nie wskazuje); `faculty`: wydział osoby pytającej."""
        config = self.searcher.config
        options = {name: value for name, value in (("group", group), ("faculty", faculty)) if value is not None}

        def search(text: str, when: date) -> SearchResult:
            return self.searcher.search(text, when, cohort, **options)

        if info.periods:
            # Pytanie porównawcze: każdy okres osobno (od ostatniego, który jest dniem odpowiedzi), wyniki przeplatane.
            found = [search(question, period.day) for period in reversed(info.periods)]
            merged = merge(found[0], found[1:], config.top_k, config.context_chars)
            return merged, [result.hits[:PERIOD_LEADS] for result in reversed(found)]
        result = search(question, day)
        if self.decompose and (pair := concept_pair(question)):
            # „Czym różni się urlop zdrowotny od urlopu nieuwarunkowanego?”: każde pojęcie osobno, a przepisy aktu,
            # w którym są oba (regulamin studiów § 46), na początek — nie urlop pracownika z regulaminu pracy.
            parts = [search(concept, day) for concept in pair]
            merged = merge(result, parts, config.top_k, config.context_chars)
            return prefer_shared_work(merged, parts), []
        if not self.decompose or not info.subquestions:
            return result, []
        return merge(result, [search(sub, day) for sub in info.subquestions],
                     config.top_k, config.context_chars), []

    def _add_fee_rules(self, fee: fees.FeeCase, result: SearchResult, day: date) -> None:
        """Pytanie o opłatę za powtarzanie: § 16 i § 18a ust. 1 zasad pobierania opłat oraz zał. 4 ze stawkami cyklu
        trafiają do przepisów dla modelu (wyliczenie się na nie powołuje)."""
        catalog = self.searcher.catalog
        have = {hit.entry.provision for hit in result.hits + result.context}
        old = not fee.cycle or fee.cycle in fees.OLD_CYCLES
        wanted = fees.rule_entries(catalog, catalog.in_force(day), old) + ([fee.rates.entry] if fee.rates else [])
        for entry in wanted:
            if entry.provision not in have:
                result.context.append(Hit(entry, 0.0, "wyliczenie opłaty", required=True))

    def _search_details(self, listed: list[Source], leads: list[tuple[Period, list[Source]]], info: QuestionInfo,
                        relevance: float | None) -> list[str]:
        """Opis wyszukiwania dla osoby pytającej: ile przepisów, najlepsze z nich (przy porównaniu — w każdym okresie),
        ocena weryfikatora."""
        details = [f"Przepisy przekazane modelowi: {len(listed)}."]
        if info.periods:
            details += [f"{period.label}: " + ("; ".join(people_heading(s.hit.entry, s.title) for s in found)
                                               if found else "brak przepisu z tego okresu.") for period, found in leads]
        else:
            details += [f"{people_heading(source.hit.entry, source.title)}." for source in listed[:3]]
        if relevance is not None:
            details.append(f"Dopasowanie najlepszych przepisów do pytania: {relevance:.2f}".replace(".", ",")
                           + f" (odmowa poniżej {self.refusal_threshold:.1f}).".replace(".", ",", 1))
        return details


def merge(main: SearchResult, parts: list[SearchResult], top_k: int, context_chars: int) -> SearchResult:
    """Wyniki pytania i podpytań (albo porównywanych okresów) na przemian, po jednym z każdego wyszukiwania, bez
    powtórzeń; na każde dodatkowe wyszukiwanie przypada kilka dodatkowych miejsc.

    Powtórzeniem jest to samo brzmienie przepisu: kolejne teksty dokumentu mają osobne wiersze z niezmienionym przepisem,
    a okresy wyszukujemy w różnych dniach. Brzmienie znalezione raz jako przyszłe, a raz jako obowiązujące, zostaje
    jako obowiązujące."""
    rankings = [main.hits] + [part.hits for part in parts]
    hits: list[Hit] = []
    seen: dict[tuple[str, str, str], int] = {}
    for position in range(max(len(ranking) for ranking in rankings)):
        for ranking in rankings:
            if position >= len(ranking):
                continue
            hit = ranking[position]
            key = _wording(hit)
            if key not in seen:
                seen[key] = len(hits)
                hits.append(hit)
            elif hits[seen[key]].upcoming and not hit.upcoming:
                hits[seen[key]] = hit
    hits = hits[: top_k + 3 * len(parts)]
    kept = {_wording(hit) for hit in hits}
    context, budget = [], context_chars
    for hit in [hit for result in [main, *parts] for hit in result.context]:
        # Ustęp, do którego odsyła wynik („osoba, o której mowa w ust. 1”), poza budżetem — jak w wyszukiwaniu.
        if _wording(hit) not in kept and (hit.required or len(hit.entry.text) <= budget):
            kept.add(_wording(hit))
            budget -= 0 if hit.required else len(hit.entry.text)
            context.append(hit)
    scores = [result.best_score for result in [main, *parts] if result.best_score is not None]
    chosen = {_wording(hit) for hit in hits}
    return SearchResult(
        main.question, main.day, main.cohort,
        list(dict.fromkeys(term for result in [main, *parts] for term in result.expansions)),
        main.references, hits, context, main.cohort_hits + [h for part in parts for h in part.cohort_hits],
        max(scores) if scores else None,
        {name: round(sum(r.seconds.get(name, 0.0) for r in [main, *parts]), 3) for name in main.seconds},
        main.groups, [hit for hit in main.rivals if _wording(hit) in chosen], main.faculty,
    )


# Porównanie dwóch pojęć: „Czym (się) różni (się) A od B?”, „Jaka jest różnica między A a B?”.
_CONCEPTS = (
    re.compile(r"\bczym\s+(?:się\s+)?różni\w*(?:\s+się)?\s+(.+?)\s+od\s+(.+?)\s*[?.!]*$", re.IGNORECASE),
    re.compile(r"\bróżnic\w*\s+(?:jest\s+|są\s+)?(?:po)?między\s+(.+?)\s+a\s+(.+?)\s*[?.!]*$", re.IGNORECASE),
)
SHARED_TOP = 3  # przepis aktu wśród tylu pierwszych wyników każdego pojęcia: akt opisuje oba


def concept_pair(question: str) -> tuple[str, str] | None:
    """Dwa porównywane pojęcia z pytania („urlop zdrowotny”, „urlopu nieuwarunkowanego”); None bez porównania."""
    for pattern in _CONCEPTS:
        if match := pattern.search(question.strip()):
            first, second = (part.strip(" ,") for part in match.groups())
            if len(first.split()) <= 8 and len(second.split()) <= 8:
                return first, second
    return None


def prefer_shared_work(merged: SearchResult, parts: list[SearchResult]) -> SearchResult:
    """Wyniki z aktu, którego przepisy są wśród `SHARED_TOP` pierwszych wyników obu pojęć, na początek (w dotychczasowej
    kolejności); bez takiego aktu — bez zmian. Z kilku takich aktów — ten z najwyższą sumą ocen rerankera: urlop
    zdrowotny i nieuwarunkowany są i w regulaminie pracy (urlop pracownika), i w regulaminie studiów (§ 46), ale
    przepisy regulaminu studiów oceniono wyżej (13,7 wobec 11,8)."""
    tops = [part.hits[:SHARED_TOP] for part in parts]
    shared = [work for work in dict.fromkeys(hit.entry.work for hit in tops[0])
              if all(any(hit.entry.work == work for hit in top) for top in tops[1:])]
    if not shared:
        return merged
    best = max(shared, key=lambda work: sum(max(hit.score for hit in top if hit.entry.work == work) for top in tops))
    merged.hits.sort(key=lambda hit: hit.entry.work != best)
    return merged


_CYCLE_TEXT = re.compile(r"(?:rocznik\w*\s+|cykl\w*\s+)?(?:19|20)\d{2}\s*/\s*(?:19|20)?\d{2}", re.IGNORECASE)


def _last_teacher(previous: list[str]) -> str | None:
    """Prowadzący z ostatnich dwóch pytań rozmowy („dr Kowalik”) — gdy rozmowa dotyczyła osoby."""
    for asked in reversed(previous[-2:]):
        if asks_person_courses(asked) and (phrase := teacher_phrase(asked)):
            return phrase
    return None


# Nawiązanie do rozmowy („tego przedmiotu”, „z nich”, „go”) — pytanie nie jest samodzielne.
_ANAPHORA = re.compile(r"\b(?:tego|tej|temu|tym|ten|ta|tą|te|tych|nich|niego|niej|nim|go|ją|jego|jej|ich|to|tam|tak)\b",
                       re.IGNORECASE)
_PLAN_INTENT = re.compile(r"\bzaj[eę]ci\w*|\bzajęć\b|\bprzedmio\w*|\bplan\w*|\bsemestr\w*|\bprowadz\w*|\begzamin\w*"
                          r"|\bile\b|\bjak\w*\b|\bczy\b|\bkiedy\b|\bkto\b|\bco\b|\bgdzie\b", re.IGNORECASE)


def self_contained(question: str, programs: Studia) -> bool:
    """Pytanie w rozmowie z własnym tematem — kierunkiem albo inną osobą — i bez nawiązań do wcześniejszych wymian
    („A jakie ma zajęcia w tym semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr studia
    magisterskie?”): odpowiadamy na nie w brzmieniu osoby pytającej."""
    if len(question.split()) < 6 or not _PLAN_INTENT.search(question):
        return False
    plain = re.sub(r"\bw\s+tym\s+(?:semestrze|roku)\b|\bna\s+tym\s+semestrze\b", " ", question, flags=re.IGNORECASE)
    if _ANAPHORA.search(plain):
        return False
    return bool(other_person(question) or mentioned_programs(question, programs))


def borrowed_person(rewritten: str, question: str) -> bool:
    """Przepisanie dokleiło osobę z rozmowy (nazwisko prowadzącego) do pytania o plan zajęć kierunku albo innej osoby."""
    plan = semester_request(question)[0] or asks_course_list(question) or other_person(question)
    if not plan:
        return False
    own = {name.lower() for name in asked_names(question)}
    return any(name.lower() not in own for name in asked_names(rewritten))


def _first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s+", text.strip(), maxsplit=1)[0] if text else ""


_ROUTER_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="rozumienie")
FAR_RANK = 20  # przepis cytowany z tak dalekiej pozycji wyszukiwania jest poboczny
FAR_GAP = 15  # przy co najmniej 3 cytatach: ostatni w rankingu, o tyle pozycji za najlepszym, jest poboczny


def related_indexes(ranks: list[int]) -> set[int]:
    """Które cytaty (indeksy) są poboczne — „Zobacz też” zamiast podstawy prawnej — według pozycji cytowanych
    przepisów w wynikach wyszukiwania. Reguła dobrana na zapisanym przebiegu ewaluacji tak, żeby nie odciąć żadnego
    wymaganego przepisu: pozycja co najmniej FAR_RANK albo — przy co najmniej 3 cytatach — ostatni z nich, gdy jest
    ponad FAR_GAP pozycji za najlepszym. Najlepszy cytat zawsze zostaje."""
    if len(ranks) < 2:
        return set()
    best, worst = min(ranks), max(ranks)
    far = {index for index, rank in enumerate(ranks) if rank >= FAR_RANK and rank != best}
    if len(ranks) >= 3 and worst > best + FAR_GAP:
        far.add(ranks.index(worst))
    return far


def split_related(citations: list[Citation], hits: list[Hit]) -> tuple[list[Citation], list[Citation]]:
    """(podstawa prawna, przepisy poboczne) — kolejność bez zmian."""
    order = {_wording(hit): position for position, hit in enumerate(hits)}
    ranks = [order.get(_wording(citation.source.hit), len(hits)) for citation in citations]
    far = related_indexes(ranks)
    return ([c for index, c in enumerate(citations) if index not in far],
            [c for index, c in enumerate(citations) if index in far])


def _fallback_text(card: ProgramCard | None, teachers: TeachersCard | None, subjects: Subjects | None,
                   forms: FormsCard | None, topics: TopicsCard | None, fee: fees.FeeCase | None,
                   asked: str = "", repeat: bool = False) -> str | None:
    """Odpowiedź z danych bez modelu (model nie odpowiedział w czasie): wyliczenie opłaty, prowadzący, plan semestru,
    karta przedmiotu, zagadnienia albo formularz; None — pytanie bez takich danych (czekamy na model)."""
    if fee is not None and fee.expected:
        return (f"Wyliczenie opłaty za powtarzanie: {'; '.join(fees.calculation(fee))}. Opłatę ustala się jako liczbę "
                "godzin zajęć × stawkę godzinową z zał. 4 do zarządzenia o wysokości opłat (§ 16 zasad pobierania "
                "opłat); decyzję wydaje dziekan.")
    if fee is not None:
        return None
    if text := quick.fallback(card, teachers, None, None, None, asked, repeat):
        return text  # zdanie wprowadzające i lista, jak w odpowiedzi natychmiastowej
    if card is not None and card.semester_unknown:
        return program_summary(card)
    if subjects is not None and subjects.cards:
        item = subjects.cards[0]
        return (f"Dane przedmiotu „{item.course.name}” ({item.program.name}, semestr {item.course.semester}, "
                f"{item.course.ects:g} ECTS, {item.course.assessment}) — koordynator, prowadzący i zasady zaliczenia "
                "z karty przedmiotu KRK — są na karcie przedmiotu poniżej.")
    if topics is not None and topics.topics:
        return f"Zagadnienia na egzamin dyplomowy ({len(topics.topics)}) są na karcie poniżej, z linkami do źródeł."
    if forms is not None and forms.forms:
        return (f"Formularz: „{forms.forms[0].title}” — do pobrania ze strony wydziału (link na karcie „Formularze” "
                "poniżej).")
    return None


def _card_summary(card: ProgramCard | None, teachers: TeachersCard | None) -> str | None:
    """Odpowiedź z danych karty, gdy model mimo kart odmówił."""
    if teachers is not None and (teachers.people or teachers.courses):
        return teachers_summary(teachers)
    if card is not None:
        return program_summary(card)
    return None


def _glossary_work(result: SearchResult, titles: dict[str, str], top: int = 3) -> bool:
    """Co najmniej 2 z `top` najlepszych wyników pochodzą z dzieła, którego tytuł zawiera rozwinięcie określenia
    potocznego z pytania (corpus/slownik.yaml)."""
    terms = [term.lower() for term in result.expansions if len(term) >= 6]
    if not terms:
        return False
    matching = [hit for hit in result.hits[:top]
                if any(term in (titles.get(hit.entry.work) or "").lower() for term in terms)]
    return len(matching) >= 2


def _faculty_hints(forms: FormsCard | None, topics: TopicsCard | None, listed: list[Source],
                   faculty: str | None) -> list[hints.Hint]:
    """Wskazówki z danych wydziałów: wykaz formularzy, zagadnienia na egzamin dyplomowy i — gdy wśród przepisów są
    dokumenty wydziałowe — zastrzeżenie, że to zasady tylko tego wydziału."""
    from ..retrieval.search import work_faculties

    found: list[hints.Hint] = []
    if forms is not None:
        found.append(forms_hint(forms))
    if topics is not None:
        found.append(topics_hint(topics))
    of_work = work_faculties()
    by_faculty: dict[str, list[int]] = {}
    for source in listed:
        owner = of_work.get(source.hit.entry.work)
        if owner:
            by_faculty.setdefault(owner, []).append(source.number)
    for owner, numbers in by_faculty.items():
        refs = ", ".join(f"[{number}]" for number in numbers)
        mine = " (wydział osoby pytającej)" if owner == faculty else ""
        found.append(hints.Hint("wydzial", f"Przepisy {refs} pochodzą ze stron wydziału {owner}{mine} i dotyczą tylko "
                                           f"jego studentów — gdy na nich opierasz odpowiedź, napisz, że to zasady "
                                           f"{owner}; na innych wydziałach mogą być inne.", numbers[0], numbers=numbers))
    return found


def _study_hints(profile: Profile | None, fee: fees.FeeCase | None, card: ProgramCard | None,
                 listed: list[Source], subjects: Subjects | None = None,
                 semester: int | None = None, rivals: list[str] | None = None,
                 exams: bool = False) -> list[hints.Hint]:
    """Wskazówki z profilu studiów, wyliczenia opłaty i programu studiów — tylko gdy są (pytania ewaluacji bez profilu
    mają wiadomość bez zmian). `semester`: bieżący semestr z rocznika i kalendarza USOS, gdy profil go nie podaje."""
    found: list[hints.Hint] = []
    if profile is not None and profile.describe():
        current = (f" Bieżący semestr studiów (z rocznika i kalendarza semestrów USOS): {semester}."
                   if semester else "")
        found.append(hints.Hint("profil", f"Osoba pytająca (profil studiów z USOS): {profile.describe()}.{current} "
                                          "Uwzględnij to, jeśli pytanie samo nie podaje innego kierunku, stopnia czy "
                                          "rocznika.", 0))
    if fee is not None:
        table = next((source.number for source in listed if fee.rates is not None
                      and source.hit.entry.provision == fee.rates.entry.provision), 0)
        # Numery przepisów, na które powołuje się wyliczenie: bez nich model cytował przepisy o czymś innym.
        rule = next((source.number for source in listed if source.hit.entry.work == "zasady-oplat"
                     and source.hit.entry.unit == "§16"), 0)
        dean = next((source.number for source in listed if source.hit.entry.work == "zasady-oplat"
                     and source.hit.entry.unit == "§18a/ust1"), 0)
        old = next((source.number for source in listed if source.hit.entry.work == "oplaty-powtarzanie"
                    and source.hit.entry.unit == "§2/ust1"), 0) if not fee.cycle or fee.cycle in fees.OLD_CYCLES else 0
        refs = "; ".join(label for label, number in (("zasada — § 16 zasad pobierania opłat", rule),
                                                     ("stawki — zał. 4", table), ("dziekan — § 18a ust. 1", dean),
                                                     ("cykle 2019/2020 i 2020/2021 — § 2 ust. 1 zasad ustalania opłat "
                                                      "za powtarzanie zajęć", old))
                         if number for label in [f"{label} [{number}]"])
        text = fee.text + (f" Powołaj się na: {refs}." if refs else "")
        found.append(hints.Hint("oplata", text, table, expected=list(fee.expected), allowed=sorted(fee.allowed),
                                ects=fee.ects_in_question))
    if card is not None:
        # Lista zajęć semestru: kontrola, czy odpowiedź wymienia wszystkie przedmioty obowiązkowe (`expected`) i opisuje
        # warianty do wyboru jako opcje (`avoid` — ich nazwy bez pozycji planu: „Historia matematyki”).
        semester = card.semester is not None and card.plan is not None
        options = [option.name[len(slot):].strip(" -–:") if (slot := card.plan.slot(option)) else option.name
                   for option in card.options] if semester else []
        found.append(hints.Hint("program", program_text(card, brief=semester), 0, lead=card.program.profile or "",
                                # bez wybranej specjalności — tylko przedmioty wspólne (specjalności osobno); pytanie
                                # o egzaminy („a z czego mam egzamin?”) — tylko przedmioty kończące się egzaminem
                                expected=[course.name for course in card.courses if not course.block
                                          and (not exams or course.assessment == "egzamin")]
                                if semester else [],
                                avoid=options, programme=card.program.name, rivals=list(rivals or [])))
    if subjects is not None:
        found.append(subject_hint(subjects))
    return found


def _draft_stream(report: Progress) -> Callable[[str], None]:
    """Szkic dla aplikacji: tekst pola „odpowiedz” z niedokończonego JSON-a, nie częściej niż co 0,1 s."""
    sent = {"text": "", "at": 0.0}

    def on_text(raw: str) -> None:
        text = partial_string(raw, "odpowiedz")
        if text and text != sent["text"] and time.perf_counter() - sent["at"] >= 0.1:
            sent.update(text=text, at=time.perf_counter())
            report("szkic", {"tekst": text})

    return on_text


def _better(repaired: Checked, first: Checked) -> bool:
    """Poprawiona wersja zastępuje pierwszą, gdy ma mniej problemów, albo tyle samo i nie gubi potwierdzonych cytatów
    (przy remisie wcześniej bywała gorsza: bez części przepisów albo warunków)."""
    if len(repaired.to_repair) != len(first.to_repair):
        return len(repaired.to_repair) < len(first.to_repair)
    confirmed = {number for number, quote in first.citations.items() if quote}
    return confirmed <= {number for number, quote in repaired.citations.items() if quote}


def _repair_request(checked: Checked) -> str:
    problems = "\n".join(f"- {problem}" for problem in checked.to_repair)
    return ("W odpowiedzi są problemy:\n" + problems + "\nPopraw je: używaj tylko przepisów z listy, przepisuj "
            "liczby dokładnie z cytowanych przepisów i nie używaj form zdradzających płeć. Zwróć cały obiekt JSON.")


_MARKERS = re.compile(r"\s*\[\d+(?:\s*,\s*\d+)*\]")  # odwołania [n] szkicu — numery z listy dla modelu, nie z kart


def _wording(hit: Hit) -> tuple[str, str, str]:
    return hit.entry.work, hit.entry.unit, hit.entry.text


def _period_leads(periods: list[Period], by_period: list[list[Hit]],
                  listed: list[Source]) -> list[tuple[Period, list[Source]]]:
    """Dla każdego porównywanego okresu przepisy z listy, które najlepiej pasowały w wyszukiwaniu tego okresu
    i obowiązywały w nim. Model dostaje je w prompcie — przy czterech okresach i kilkudziesięciu przepisach pomijał
    okres („semestr zimowy 2025/2026”) albo nie pisał, że dla innego nie ma danych."""
    by_wording = {_wording(source.hit): source for source in listed}
    leads = []
    for period, hits in zip(periods, by_period):
        found = [by_wording[_wording(hit)] for hit in hits if _wording(hit) in by_wording]
        unique = {id(source): source for source in found}.values()
        leads.append((period, [source for source in unique if covered(source.hit, [period])]))
    return leads


def _analysis_details(notes: list[str], info: QuestionInfo, day: date, cohort: str | None,
                      problems: list[str]) -> list[str]:
    """Co wynika z pytania: rozumienie pytania z rozmowy, dzień stanu prawnego albo porównywane okresy, rocznik,
    podział na podpytania."""
    details = list(notes)
    if not info.periods and not any(note.startswith("Stan prawny") for note in notes):
        details.append(f"Stan prawny na {polish_date(day)}")  # „… 2026 r.” — z kropką na końcu
    if cohort and not any("rocznik" in note for note in notes):
        details.append(f"Cykl kształcenia: {cohort}.")
    if info.subquestions:
        details.append("Pytanie złożone — każdą część wyszukuję osobno: "
                       + "; ".join(f"„{sub}”" for sub in info.subquestions) + ".")
    if any(problem.startswith("analiza pytania") for problem in problems):
        details.append("Analiza pytania nie powiodła się — przyjęto dzień wybrany w aplikacji.")
    return details


def _check_details(checked: Checked, listed: list[Source]) -> list[str]:
    """Wynik kontroli szkicu dla osoby pytającej: potwierdzone cytaty i problemy, o których poprawę prosimy model —
    bez poleceń dla modelu (część po dwukropku), z oznaczeniami przepisów zamiast numerów z listy dla modelu."""
    by_number = {source.number: source for source in listed}

    def named(match: re.Match[str]) -> str:
        source = by_number.get(int(match.group(1)))
        return f"„{card_titles(source.hit.entry, source.title)[0]}”" if source else match.group(0)

    confirmed = sum(1 for quote in checked.citations.values() if quote)
    details = [f"Potwierdzone cytaty: {confirmed} z {len(checked.citations)} wskazanych przepisów."
               if checked.citations else "Szkic nie wskazuje żadnego przepisu."]
    for problem in checked.to_repair:
        short = re.sub(r"\[(\d+)\]", named, problem).split(": ", 1)[0].split(" — ", 1)[0]
        details.append(f"Do poprawy: {short}.")
    if checked.citations and not checked.to_repair:
        details.append("Liczby i odwołania zgadzają się z cytowanymi przepisami.")
    return details
