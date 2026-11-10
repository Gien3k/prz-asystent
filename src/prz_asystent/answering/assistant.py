"""Odpowiedź na pytanie: zrozumienie tury w rozmowie, karty danych studiów albo przepisy z odpowiedzią Bielika.

Kroki:
0. zrozumienie tury (`dialog.resolver.resolve_turn_intent_and_state`): stan rozmowy (podmiot, rama studiów, pokazane
   encje), intencja z argumentami i droga odpowiedzi — przycisk to akcja na stanie, a model jest pytany tylko wtedy,
   gdy kod nie rozumie całej wiadomości (jedno wywołanie, delta slotów pilnowana przez kod);
1. droga danych: karty z magazynu studiów (lista semestru, przedmiot, prowadzący, formularze, zagadnienia, opłata,
   narzędzia) — tekst z szablonu, gdy pytanie jest proste, albo od modelu z kartą jako wskazówką;
2. droga prawna: analiza pytania (Bielik) — dzień stanu prawnego i rocznik z treści pytania, podział pytania
   złożonego; wyszukiwanie przepisów obowiązujących w tym dniu; dopytanie o rocznik, gdy odpowiedź od niego zależy;
3. odpowiedź Bielika (JSON): przepisy z dosłownymi cytatami, ocena podstawy, tekst z odwołaniami [n];
4. kontrole odpowiedzi i jedna prośba o poprawkę, gdy coś się nie zgadza; ostrzeżenia z metadanych;
5. pamięć rozmowy (pokazane encje), nawiązanie do zmiany od poprzedniej tury, przełączniki i podpowiedzi z akcjami.

Pytanie łączone (kilka intencji w jednej wiadomości) dostaje odpowiedź z każdej części: dwie części z danych — obie
karty i oba akapity bez modelu; część z danych i część o przepisy — karta z danych i odpowiedź prawna z podstawą.

Potok nie czyta tekstu pytania sam (zasada Z1): o tym, czego pytanie dotyczy, mówi mu rozstrzygnięcie tury.
"""

from __future__ import annotations

import time
from concurrent.futures import Future, ThreadPoolExecutor
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from functools import partial
from pathlib import Path
from typing import Any, Literal

from ..config import Settings
from ..dialog import bridge, render, suggest
from ..dialog.interpret import interpret as interpret_turn
from ..dialog.lexicon import comparison as comparison_periods, concept_pair, person_lemmas, read as read_question
from ..dialog.memory import remember
from ..dialog.resolver import Resolution, resolve_turn_intent_and_state
from ..dialog.state import ConversationState, course_key, from_json, rehydrate
from ..llm import LLMClient, LLMError
from ..retrieval.encoders import Reranker
from ..retrieval.search import Clock, Hit, Searcher, SearchResult, expanded_query
from ..versions.store import DB_PATH
from . import hints, legaltext
from . import instant as quick
from . import tools
from .checks import (PERIOD_TAG, PROGRAMME_CONFLICT, SEMESTER_LIST, Checked, Metadata, check, missing_amounts,
                     semester_missing, strip_course_rules, strip_foreign_forms, strip_own_profile, warnings)
from .clarify import (Choice, Clarification, course_clarification, form_choices, person_clarification,
                      semester_clarification, speciality_choices, variant_clarification, variant_switches)
from .people import TeachersCard, course_teachers_card, teachers_card, teachers_data, teachers_hint, teachers_summary
from .prompt import (ComparisonDraft, Draft, Source, answer_messages, card_titles, covered, partial_string,
                     people_heading, sources)
from ..profile import Profile
from ..programs.match import mentioned_programs, programs_for, studies
from ..studia.store import Studia, krk_fetcher
from . import fees
from .question import Period, QuestionInfo, Turn, analyze, compare, comparison_topic, polish_date, said
from .faculty import (FormsCard, TopicsCard, faculty_of, forms_card, forms_data, forms_hint, missing_form,
                      programme_code, topics_card, topics_data, topics_hint)
from .studies import (ProgramCard, cohort_on_semester, current_semester, program_card, program_summary, program_text,
                      programme_rivals)
from .subjects import Subjects, subject_cards, subject_hint, subject_text

Progress = Callable[[str, dict[str, Any]], None]  # (zdarzenie, dane): etap, szkic odpowiedzi

COHORT_QUESTION = (
    "Odpowiedź zależy od roku akademickiego, w którym rozpoczęły się studia (cyklu kształcenia) — na przykład "
    "wysokość opłat ustala się osobno dla każdego cyklu. Podaj, proszę, ten rok, np. „2024/2025” albo "
    "„zaczynam studia w tym roku”."
)
NO_BASIS = "W dokumentach uczelni dostępnych w systemie nie ma odpowiedzi na to pytanie."
FAILURE = "Nie udało się przygotować odpowiedzi. Spróbuj zadać pytanie jeszcze raz, krócej albo innymi słowami."
SMALL_TALK = ("Proszę bardzo. Jeśli chcesz, pytaj dalej — o plan innego semestru, prowadzących, formularze albo "
              "przepisy.")
VERIFIED_HITS = 5  # ile najlepszych wyników ocenia weryfikator przed odpowiedzią
DATA_SOURCES = 6  # przepisy dla modelu przy odpowiedzi z karty danych (lista semestru, prowadzący, przedmiot)
# Odpowiedź z danych studiów albo z wyliczenia opłaty: cała odpowiedź do ANSWER_BUDGET s (szkic i poprawka modelu
# dostają resztę, co najmniej MIN_DEADLINE s), potem tekst z danych karty — odpowiedź nie czeka minutę na API.
ANSWER_BUDGET = 22.0
MIN_DEADLINE = 8.0
REPAIR_MIN = 7.0  # tyle sekund co najmniej musi zostać, żeby prosić model o poprawkę
PERIOD_LEADS = 1  # najlepszy wynik wyszukiwania każdego porównywanego okresu wskazany modelowi (drugi — np. dochód
# uprawniający do stypendium socjalnego przy pytaniu o stypendium rektora — sprowadzał odpowiedź na inne świadczenia)
_YEAR = legaltext._YEAR  # zgodność wsteczna (testy)
HISTORY_TURNS = 4  # tyle ostatnich wymian odtwarza stan rozmowy bez stanu (dawne rozmowy, testy z samą historią)
Kind = Literal["odpowiedz", "odmowa", "dopytanie", "blad"]
_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="analiza")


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
    question: str  # pytanie osoby pytającej (albo napis przycisku)
    day: date
    cohort: str | None
    asked: str = ""  # pytanie, na które system odpowiadał (pełne brzmienie z rozmowy)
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
    suggestions: list[Choice] = field(default_factory=list)  # podpowiedzi kolejnych pytań (akcje na stanie)
    related: list[Citation] = field(default_factory=list)  # przepisy poboczne („Zobacz też”), poza podstawą prawną
    instant: bool = False  # odpowiedź złożona w kodzie z danych kart (bez analizy pytania i odpowiedzi modelu)
    tool: dict[str, Any] | None = None  # karta narzędzia: kalkulator, treści kształcenia, porównanie (answering/tools)
    state: ConversationState | None = None  # stan rozmowy po tej turze (do aplikacji i kolejnego pytania)
    switches: list[dict[str, Any]] = field(default_factory=list)  # przełączniki nad tabelą (semestr, forma, rocznik)
    context: dict[str, Any] | None = None  # pasek „Rozmawiamy o: …” nad polem pytania
    via: str = ""  # akcja | leksykon | model | awaryjnie — skąd zrozumienie tury
    llm_calls: int = 0  # wywołania modelu na zrozumienie tury (0 albo 1)
    clarify_reason: str = ""  # powód dopytania (wariant, semestr, osoba, przedmiot, intencja, odwołanie)
    parts: int = 1  # pytanie łączone: liczba części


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
        # albo pożyczoną z innego rocznika kartę przedmiotu pobiera w trakcie odpowiedzi.
        # Z inną bazą korpusu (testy, ewaluacja na kopii) — magazyn studiów obok niej.
        studia_db = settings.studia_db if db_path == DB_PATH else db_path.with_name(settings.studia_db.name)
        self.programs = Studia(studia_db, fetch=krk_fetcher() if settings.krk_on_demand else None)
        # Interpreter modelu (jedno wywołanie, gdy kod nie rozumie całej wiadomości); atrapy modelu w testach go nie
        # mają — testy podstawiają własny (`interpreter`).
        self.interpreter: Callable[..., Any] | None = (
            partial(interpret_turn, self.llm, store=self.programs) if isinstance(self.llm, LLMClient) else None)
        self.backfill = None
        if settings.krk_on_demand and settings.krk_backfill:
            from ..studia.dociaganie import Backfill

            self.backfill = Backfill(self.programs)

    # --- tura rozmowy

    def ask(self, question: str, day: date | None = None, cohort: str | None = None,
            history: list[Turn] | None = None, progress: Progress | None = None,
            profile: Profile | None = None, chosen: bool = False, instant: bool = True,
            state: ConversationState | dict | None = None, action: dict | None = None) -> Response:
        """Odpowiedź na pytanie według stanu prawnego na `day` (domyślnie dziś). `history`: wcześniejsze wymiany
        (tekst ostatniej wymiany dla modelu; bez `state` — z nich odtwarzany stan); `progress(zdarzenie, dane)`:
        kolejne etapy i szkic odpowiedzi dla aplikacji; `profile`: profil studiów z USOS; `state`: stan rozmowy
        z poprzedniej odpowiedzi (`Response.state` albo JSON z aplikacji); `action`: akcja przycisku (łatka stanu —
        wtedy `question` to tylko napis przycisku); `chosen`: pytanie z dawnego przycisku (pełne pytanie)."""
        account = profile if profile is not None and profile.wlaczony else None
        selected = day or date.today()
        started = time.perf_counter()
        current = self.conversation(state, history, account, selected)
        early = self._early_analysis(current, question, action, selected, chosen)
        res = resolve_turn_intent_and_state(current, question, action, account, selected, self.programs,
                                            None if chosen else self.interpreter, cohort=cohort, history=history,
                                            chosen=chosen)
        if self._model_only_data(res, current, selected, account):
            # Pierwsze pytanie, które za pytanie o dane uznał tylko model, a karta danych nic nie znajduje: droga
            # prawna w brzmieniu osoby (jak dawne sprawdzenie postaci kanonicznej).
            res = replace(res, route="przepisy", act=replace(res.act, intent="przepisy"), reading=res.mentions.reading,
                          text=res.question, studies=None, fresh=True, courses=None, people=None)
        response = self._respond(res, selected, cohort, history, progress, instant, early, account)
        return self._finish(res, response, account, started)

    def conversation(self, state: ConversationState | dict | None, history: list[Turn] | None,
                     profile: Profile | None, day: date) -> ConversationState | None:
        """Stan rozmowy: z poprzedniej odpowiedzi, z JSON od klienta (po sprawdzeniu kluczy w magazynie) albo
        odtworzony z historii (resolver bez modelu i karty z danych dla każdej wymiany)."""
        if isinstance(state, ConversationState):
            return state
        if isinstance(state, dict):
            parsed = from_json(state)
            if parsed is not None:
                return rehydrate(parsed, self.programs, self.searcher.catalog, person_lemmas())
        if history:
            return self._replay(history[-HISTORY_TURNS:], profile, day)
        return None

    def _replay(self, history: list[Turn], profile: Profile | None, day: date) -> ConversationState | None:
        current: ConversationState | None = None
        for turn in history:
            when = turn.day or day
            res = resolve_turn_intent_and_state(current, turn.question, None, profile, when, self.programs)
            response = None
            if res.route != "przepisy":
                try:
                    response = self._respond(res, when, None, None, None, True, None, profile, data_only=True)
                except Exception:  # noqa: BLE001 — odtworzenie stanu nie może przerwać odpowiedzi
                    response = None
            if response is None:
                kind = turn.kind if turn.kind in ("odpowiedz", "odmowa", "dopytanie", "blad") else "odpowiedz"
                response = Response(kind, turn.answer or "", turn.question, when, None, asked=res.text)
            current = remember(res.state, response, res, self.programs)
        return current

    def _model_only_data(self, res: Resolution, current: ConversationState | None, day: date,
                         account: Profile | None) -> bool:
        """Intencja danych tylko od modelu (wzorce kart jej nie widzą) w pierwszej turze, a dane jej nie potwierdzają:
        brak karty z odpowiedzią (sama metryczka, dopytanie o rocznik opłaty, nic)."""
        if res.via != "model" or res.route not in ("dane", "narzedzie") or (current is not None and current.turn > 0):
            return False
        if res.mentions is None or res.mentions.reading.intent() is not None:
            return False
        try:
            probe = self._respond(res, day, None, None, None, True, None, account, data_only=True)
        except Exception:  # noqa: BLE001 — sprawdzenie nie może przerwać odpowiedzi
            return True
        if probe is None or probe.kind != "odpowiedz":
            return True
        return not any(item is not None for item in (probe.program and probe.program.courses or None, probe.subjects,
                                                     probe.teachers, probe.forms, probe.topics, probe.tool)) and not (
            probe.fee is not None and probe.fee.expected)

    def _early_analysis(self, current: ConversationState | None, question: str, action: dict | None, day: date,
                        chosen: bool) -> Future | None:
        """Pierwsza tura pytania o przepisy: analiza pytania startuje razem z interpreterem (jak dawniej router)."""
        if action or chosen or not isinstance(self.llm, LLMClient) or (current is not None and current.turn > 0):
            return None
        if read_question(question).intent() is not None:
            return None
        return _POOL.submit(analyze, self.llm, question, day)

    def _respond(self, res: Resolution, day: date, cohort: str | None, history: list[Turn] | None,
                 progress: Progress | None, instant: bool, early: Future | None, account: Profile | None,
                 data_only: bool = False) -> Response | None:
        if res.route == "laczone":
            return self._composite(res, day, cohort, history, progress, instant, account, data_only)
        if res.route == "dopytanie" and res.clarification is not None:
            return self._clarified(res.clarification, res.question, res.text, day, cohort, Clock())
        if res.route == "rozmowa":
            response = Response("odpowiedz", SMALL_TALK, res.question, day, cohort, asked=res.question, instant=True,
                                steps=[Step("analiza", "Rozmowa", ["Podziękowanie albo potwierdzenie — bez danych "
                                                                   "i bez modelu językowego."])])
            return response
        return self._answer(res, day, cohort, history, progress, instant, early, account, data_only)

    def _finish(self, res: Resolution, response: Response, profile: Profile | None, started: float) -> Response:
        response.question = res.question
        response.asked = response.asked or res.text
        response.via, response.llm_calls = res.via, res.llm_calls
        if res.via == "model":
            response.steps.insert(0, Step("analiza", "Rozumienie pytania", [
                "Model językowy rozpoznał, czego dotyczy wiadomość (jedno wywołanie); wartości sprawdzone w kodzie."]))
        state = remember(res.state, response, res, self.programs)
        response.state = state
        response.switches = suggest.switches(res, response, self.programs)
        response.suggestions = suggest.next_actions(res, response, profile)
        response.context = render.bar(state)
        if state.subject.mode != "self":
            response.text, removed = strip_own_profile(response.text)
            response.problems += [f"usunięto zdanie o profilu osoby pytającej: „{sentence}”" for sentence in removed]
        if self.backfill is not None:
            self._queue_borrowed(response)
        response.seconds = {**response.seconds, "razem": round(time.perf_counter() - started, 3)}
        return response

    def _queue_borrowed(self, response: Response) -> None:
        """Listy (lista semestru, karta osoby): karty pożyczone z innego rocznika do kolejki dociągania w tle."""
        keys: list[tuple[str, str, str | None]] = []
        card = response.program
        if card is not None and card.semester:
            keys += [(course.mk, card.program.cycle, course.card_format) for course in card.courses if course.mk]
        if response.teachers is not None:
            keys += [(item.mk, item.cycle, None) for person in response.teachers.people for item in person.courses
                     if item.mk and item.cycle]
        if keys:
            borrowed = set(self.programs.borrowed_cards([(mk, cycle) for mk, cycle, _ in keys]))
            self.backfill.add([key for key in keys if (key[0], key[1]) in borrowed])

    # --- pytanie łączone

    def _composite(self, res: Resolution, day: date, cohort: str | None, history: list[Turn] | None,
                   progress: Progress | None, instant: bool, account: Profile | None,
                   data_only: bool = False) -> Response:
        """Kilka intencji w jednej wiadomości: odpowiedź z każdej części, karty wszystkich części razem."""
        pieces: list[tuple[Resolution, Response]] = []
        legal: Response | None = None
        for part in res.parts:
            if part.route == "przepisy":
                if legal is None and not data_only:
                    legal = self._answer(part, day, cohort, history, progress, instant, None, account)
                    pieces.append((part, legal))
                continue
            made = self._respond(part, day, cohort, history, None, instant, None, account, data_only=True)
            if made is not None:
                pieces.append((part, made))
        if not pieces:
            return Response("blad", FAILURE, res.question, day, cohort, asked=res.question)
        main = legal or pieces[0][1]
        merged = replace(main, question=res.question, asked=" | ".join(part.text for part, _ in pieces),
                         parts=len(pieces), steps=list(main.steps), notes=list(main.notes),
                         problems=list(main.problems), choices=list(main.choices))
        texts = []
        for part, made in pieces:
            texts.append(made.text)
            if made is main:
                continue
            for name in ("program", "teachers", "fee", "forms", "topics", "tool"):
                if getattr(merged, name) is None and getattr(made, name) is not None:
                    setattr(merged, name, getattr(made, name))
            if made.subjects is not None:
                if merged.subjects is None:
                    merged.subjects = made.subjects
                else:
                    merged.subjects = replace(merged.subjects, cards=merged.subjects.cards + made.subjects.cards)
            merged.choices += made.choices
            merged.notes += [note for note in made.notes if note not in merged.notes]
        merged.text = "\n\n".join(text for text in texts if text)
        # Część z danych odpowiada sama: odmowa albo dopytanie w jednej części nie jest odmową całej wiadomości.
        data_answered = any(made.kind == "odpowiedz" for part, made in pieces if part.route != "przepisy")
        merged.kind = "dopytanie" if all(made.kind == "dopytanie" for _, made in pieces) else (
            "odpowiedz" if data_answered or main.kind == "dopytanie" else main.kind)
        merged.instant = legal is None
        merged.steps.insert(0, Step("analiza", "Pytanie łączone", [
            f"Wiadomość ma {len(pieces)} części — każdą obsłużono osobno: "
            + "; ".join(f"„{part.question}”" for part, _ in pieces) + "."]))
        return merged

    # --- odpowiedź na jedną intencję

    def _answer(self, res: Resolution, selected: date, cohort: str | None, history: list[Turn] | None,
                progress: Progress | None, instant: bool = True, early: Future | None = None,
                account: Profile | None = None, data_only: bool = False) -> Response | None:
        """Odpowiedź dla zrozumianej tury: karty danych i tekst z szablonu albo od modelu, przepisy z podstawą."""
        r = res.reading
        question = res.question
        asked = res.text
        profile = res.turn_profile
        started = time.perf_counter()
        clock = Clock()
        report = progress or (lambda event, data: None)
        problems: list[str] = list(res.problems)
        notes: list[str] = []
        # Dzień zmieniony w aplikacji od poprzedniego pytania jest świadomym wyborem: okres z wcześniejszej rozmowy
        # nie może go nadpisać.
        new_day = bool(history) and history[-1].day is not None and history[-1].day != selected
        # Okresy porównania z własnych słów osoby pytającej („teraz a rok wcześniej”), liczone od dnia z aplikacji.
        own = comparison_periods(question, selected)
        report("etap", {"nazwa": "analiza"})
        # Pytanie proste o dane studiów: bez analizy przez model; gdy karta danych nie odpowie sama, całość powtarzamy
        # zwykłą drogą (`instant=False`).
        wants_tool = instant and not own and r.tool is not None
        fast = data_only or (instant and not own and not r.concept and (r.candidate or wants_tool))
        # Intencja „przepisy” od modelu przy wzorcach danych: pytanie nie dostaje listy zajęć semestru
        # („Ile wynosi stypendium rektora w tym semestrze?”).
        legal_only = res.route == "przepisy" and r.intent() is not None

        def slow() -> Response | None:
            if data_only:
                return None
            return self._answer(res, selected, cohort, history, progress, False, early, account)

        try:
            if fast:
                info = QuestionInfo(cohort=r.cohort)
            elif early is not None and asked == question:
                info = early.result()
            else:
                info = analyze(self.llm, asked, selected)
            if new_day and asked != question and info.moment and not said(info.moment, question):
                # Model przeniósł okres z rozmowy: odpowiadamy na pytanie w brzmieniu osoby pytającej.
                asked = question
                info = analyze(self.llm, asked, selected)
        except LLMError as error:  # bez analizy: dzień z aplikacji, bez rocznika i podziału pytania
            info = QuestionInfo()
            problems.append(f"analiza pytania nie powiodła się: {error}")
        if own and info.periods != own:
            compare(info, own)  # analiza zgubiła albo zmieniła okresy z pytania (albo się nie udała)
        if asked != question:
            notes.append(f"Pytanie rozumiane jako: „{asked}”.")
        clock.lap("analiza")
        day, cohort = info.day or selected, cohort or res.cohort or info.cohort
        explicit_cycle = bool(cohort)  # rocznik z pytania albo wybrany w aplikacji (nie z profilu)
        logged = account is not None
        subject = res.state.subject
        if subject.mode == "other_person" and account is not None and res.route != "przepisy":
            notes.append("Pytanie dotyczy innej osoby — bez Twojego profilu studiów (USOS): kierunek, stopień, forma, "
                         "rocznik i semestr tylko z pytania i rozmowy.")
        cohort_from_profile = False
        if not cohort and profile is not None and profile.cycle and (res.fresh or res.studies is None
                                                                     or not res.studies.cycle):
            # Rocznik z profilu USOS: najniższe pierwszeństwo (po pytaniu, rozmowie i wyborze w aplikacji).
            cohort, cohort_from_profile = profile.cycle, True
            notes.append(f"Rocznik (cykl kształcenia) {cohort} — z Twojego profilu studiów (USOS).")
        mine = profile.studies() if profile is not None else None
        if res.fresh or res.studies is None:
            found_studies = studies(asked, self.programs, mine, cohort)
        else:
            found_studies = res.studies
            if cohort and res.cohort and found_studies.cycle != cohort:
                found_studies = replace(found_studies, cycle=cohort, semester=None, start=None)
        # Wydział osoby pytającej (pytanie, kierunek, profil): dokumenty innych wydziałów schodzą niżej w wynikach,
        # a formularze są z jego strony.
        faculty = faculty_of(asked, found_studies, self.programs)
        chosen_names = {course.name for course in res.courses} if res.courses else None
        structured = not res.fresh
        if wants_tool and (made := tools.answer(asked, self.programs, self.searcher.catalog, found_studies, day,
                                                tool=r.tool if structured else None,
                                                semester=r.semester if structured else None, chosen=chosen_names)):
            # Kalkulator „jeśli nie zdam”, treści kształcenia, porównanie specjalności: karta i tekst z danych.
            listed = [Source(number, Hit(entry, 0.0, "narzędzie", required=True),
                             self.searcher.catalog.titles.get(entry.work, entry.work))
                      for number, entry in enumerate(made.entries, start=1)]
            text = made.text
            if lead := bridge.reference_lead(res):
                text = f"{lead}\n\n{text}"
            response = Response("odpowiedz", text, question, day, cohort, asked=asked, notes=notes + info.notes,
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
        if wants_tool and not r.candidate:
            return slow()  # narzędzie nie ma danych dla tego pytania — zwykła droga (z analizą pytania)
        fee: fees.FeeCase | None = None
        if r.fee:
            fee = fees.fee_case(asked, self.searcher.catalog, self.programs, found_studies,
                                courses=res.courses if structured else None)
        card: ProgramCard | None = None
        # „Jakie przedmioty prowadzi dr Strzałka (w tym semestrze)?” — osoba z kart przedmiotów: przed listą semestru
        # osoby pytającej i przed dopasowaniem przedmiotu po nazwie.
        teachers: TeachersCard | None = None
        if fee is None:
            if res.people is not None:
                teachers = teachers_card(question, self.programs, found_studies, day, people=res.people,
                                         term=res.act.term, programme=res.where,
                                         level=res.assumed.get("where_level"))
            elif not (structured and res.act.intent in ("prowadzacy", "przedmiot")):
                teachers = teachers_card(asked, self.programs, found_studies, day)
        if teachers is not None and (who := person_clarification(teachers.ambiguous, res.act.intent
                                                                 if res.act.intent in ("konsultacje",
                                                                                       "przedmioty_osoby")
                                                                 else "przedmioty_osoby", res.act.term)):
            return self._clarified(who, question, asked, day, cohort, clock, notes)
        # Lista zajęć semestru: numer z pytania albo z rozmowy, a bez niego bieżący semestr z profilu (USOS, „Twoje
        # studia”) albo z rocznika i kalendarza USOS; u innej osoby — 1. semestr (przyjęty, z przełącznikiem).
        semester, semester_source = None, None
        wants_semester, asked_number = (r.semester_list, r.semester) if teachers is None and not legal_only \
            else (False, None)
        if wants_semester and asked_number is None and res.assumed.get("semester") == "domyslny":
            asked_number = res.state.frame.semester
        # „Jakie przedmioty prowadzi dr X?” to pytanie o osobę, nie o listę przedmiotów programu.
        listing = (r.listing or (r.course_list and not legal_only)) and teachers is None
        if found_studies.name and not found_studies.from_profile and fee is None and teachers is None:
            # Kierunek spoza profilu (inna osoba, inny kierunek, brak profilu): wariantu (wydział, stopień) nie
            # zgadujemy ani nie bierzemy z profilu — dopytanie z przyciskami.
            if wants_semester or r.course_list:
                variant = variant_clarification(found_studies, self.programs, profile_used=logged)
                if variant is not None:
                    return self._clarified(variant, question, asked, day, cohort, clock, notes)
            if wants_semester and not asked_number and not explicit_cycle:
                rows = programs_for(found_studies, self.programs)
                row = next((row for row in rows if row.form == "stacjonarne"), rows[0]) if rows else None
                if row is not None and (which := semester_clarification(row)):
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
        if card is not None and card.semester_unknown and (which := semester_clarification(card.program, own=True)):
            # Semestru osoby nie da się ustalić (brak rocznika albo studia poza planem): przyciski z semestrami.
            return self._clarified(which, question, asked, day, cohort, clock, notes, program=card)
        forms = (forms_card(r.text if structured else asked, self.programs, faculty,
                            programme_code(found_studies, self.programs),
                            found_studies.level) if fee is None and teachers is None else None)
        topics = topics_card(asked, self.programs, found_studies) if fee is None and teachers is None else None
        subjects: Subjects | None = None
        # Lista przedmiotów programu na karcie wyklucza wyszukiwanie w kartach: dwie wskazówki naraz kończyły się
        # odpowiedzią w stylu odmowy.
        listed_courses = card is not None and bool(card.courses) and r.course_list
        if fee is None and forms is None and topics is None and not wants_semester and not listed_courses \
                and teachers is None and (r.course or res.courses):
            subjects = subject_cards(asked, self.programs, found_studies,
                                     courses=res.courses if structured and res.courses else None,
                                     intents=r.subject_intents if structured else None)
            if subjects is not None and subjects.ambiguous and subjects.program is not None and (
                    which := course_clarification(subjects.ambiguous_rows, subjects.program,
                                                  "prowadzacy" if subjects.intents == ["prowadzący"] else "przedmiot",
                                                  subjects.intents[0] if len(subjects.intents) == 1 else None)):
                return self._clarified(which, question, asked, day, cohort, clock, notes)
        if teachers is None and subjects is None and fee is None and forms is None and topics is None \
                and not wants_semester and not found_studies.name:
            # „Kto prowadzi historię matematyki?” bez kierunku w pytaniu i profilu: karty o tej nazwie z kierunków.
            teachers = course_teachers_card(asked, self.programs, found_studies)
        if not info.periods and self.decompose and r.concept:
            info.subquestions = []  # zamiast podziału z analizy: każde z porównywanych pojęć osobno
            info.notes.append(f"Porównanie pojęć: „{r.concept[0]}” i „{r.concept[1]}” — każde wyszukuję osobno.")
        steps: list[Step] = []

        def step(stage: str, title: str, details: list[str], text: str | None = None) -> None:
            steps.append(Step(stage, title, [detail for detail in details if detail], text))
            report("krok", steps[-1].data())

        step("analiza", "Analiza pytania", _analysis_details(notes + info.notes, info, day, cohort, problems))
        if fee is not None and r.fee_amount and not fee.cycle:
            # Pytanie o kwotę za powtarzanie bez rocznika: dopytanie o wszystko, czego brakuje, za jednym razem.
            response = Response("dopytanie", fees.fee_question(fee), question, day, cohort, asked=asked,
                                notes=notes + info.notes, problems=problems, steps=steps, periods=info.periods,
                                fee=fee)
            response.seconds = clock.laps
            return response
        if data_only and not any(item is not None for item in (card, subjects, forms, topics, teachers)) and not (
                fee is not None and fee.expected and fee.rate):
            return None
        # Metryczka programu raz na ramę: poprzednia tura dotyczyła już tego kierunku.
        repeat = card is not None and res.state.turn > 1 and not res.transition.new_frame and bool(history or
                                                                                                   not res.fresh)
        lead, note = bridge.semester_lead(res, card, self.programs) if card is not None and card.semester \
            else (None, None)
        who_has = bridge.has(subject) if lead and subject.mode == "other_person" else None
        reference = bridge.reference_lead(res)
        ready = None
        if fast:
            ready = (quick.instant(r, card, teachers, subjects, forms, topics, repeat, own=found_studies.from_profile,
                                   lead=lead, note=note, who=who_has, reference=reference) if fee is None else None)
            if ready is None and not (fee is not None and fee.expected and fee.rate):
                if data_only:
                    ready = _fallback_text(card, teachers, subjects, forms, topics, fee, r, repeat) or ""
                else:
                    return slow()
        elif any(item is not None for item in (card, subjects, forms, topics, teachers)):
            # Karty danych od razu do aplikacji — zanim model napisze tekst.
            report("karty", {"odpowiedz": Response("odpowiedz", "", question, day, cohort, asked=asked, program=card,
                                                   subjects=subjects, forms=forms, topics=topics, teachers=teachers)})
        report("etap", {"nazwa": "wyszukiwanie", "dzien": polish_date(day), "okresy": len(info.periods)})
        # Rocznik wyliczony z semestru innej osoby — także dla przepisów zależnych od cyklu.
        searched_cohort = cohort or (found_studies.cycle if derived_cycle else None)
        if ready is not None or data_only:  # odpowiedź z samych danych: bez wyszukiwania przepisów
            result, by_period = SearchResult(asked, day, searched_cohort, [], [], [], [], [], None, {},
                                             faculty=faculty), []
        else:
            result, by_period = self._search(asked, info, day, searched_cohort,
                                             profile.group if profile is not None else None, faculty, r.concept)
        clock.lap("wyszukiwanie")
        response = Response("odpowiedz", "", question, day, cohort, asked=asked, notes=notes + info.notes,
                            problems=problems, search=result, periods=info.periods, steps=steps, program=card,
                            subjects=subjects, forms=forms, topics=topics, teachers=teachers, fee=fee,
                            cohort_from_profile=cohort_from_profile,
                            profile=profile.describe() if profile is not None else None)
        if card is not None and card.semester and card.plan is not None:
            # Lista semestru bez wybranej specjalności — przyciski specjalności (forma i semestr: przełączniki nad
            # tabelą, `dialog.suggest.switches`).
            if not card.plan.complete and not card.block:
                response.choices += speciality_choices(card.program)
        elif found_studies.name and not found_studies.from_profile and fee is None and teachers is None:
            # Program przyjęty domyślnie (pytanie o parametr kierunku albo o przedmiot bez wydziału czy stopnia):
            # przełączniki na pozostałe warianty kierunku.
            shown = card.program if card is not None else (subjects.cards[0].program if subjects is not None
                                                           and subjects.cards else None)
            if shown is not None:
                response.choices += variant_switches(found_studies, self.programs, shown)
                if card is not None and not card.semester:
                    response.choices += form_choices(found_studies, self.programs, card.program)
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
            text = fees.fee_question(fee) if fee is not None and r.fee_amount else COHORT_QUESTION
            response.kind, response.text, response.seconds = "dopytanie", text, clock.laps
            return response
        self._add_income_table(asked, result, day)
        if fee is not None:
            self._add_fee_rules(fee, result, day)
        # Odpowiedź z karty danych: model dostaje tylko kilka najlepszych przepisów — 38–77 przepisów obok karty
        # wydłużało odpowiedź ponad 25 s.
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
            if reference:
                response.text = f"{reference}\n\n{response.text}"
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
        targeted += _study_hints(profile, fee, card, listed, subjects, current, rivals, exams=r.exams)
        targeted += _faculty_hints(forms, topics, listed, faculty)
        if teachers is not None:
            targeted.append(teachers_hint(teachers))
        texts = [hint.text for hint in targeted]
        # W rozmowie (stan niepusty) jeden wiersz kontekstu we wskazówkach — bez zmiany głównego polecenia; pytania
        # jednoturowe mają wiadomość bajt w bajt jak dotąd.
        if res.route == "przepisy" and (line := render.context_line(res.state)):
            texts.append(line)
        leads = _period_leads(info.periods, by_period, listed)
        if self.verifier is not None and result.hits:
            passages = [self.searcher.passage(hit.entry) for hit in result.hits[:VERIFIED_HITS]]
            # Jak w wyszukiwaniu („dziekanka” → „urlop od zajęć”), ale bez roku kalendarzowego; w pytaniu
            # porównawczym sam temat — okresy wyznaczyły już wyszukiwanie.
            plain = comparison_topic(asked) if info.periods else legaltext.without_year(asked)
            query = expanded_query(plain, result.expansions)
            response.relevance = round(float(self.verifier.scores(query, passages).max()), 2)
            clock.lap("weryfikacja")
            # Weryfikator zaniża ocenę długich tabel liczb: tabela opłat dla rocznika osoby pytającej wśród
            # najlepszych wyników oznacza pytanie o opłaty, więc o braku podstawy decyduje wtedy model.
            fee_table = any(hit.entry.cycle for hit in result.hits[:VERIFIED_HITS])
            # Wyliczenie opłaty i karta programu same odpowiadają na pytanie — bez odmowy przed modelem.
            computed = any(item is not None for item in (fee, card, subjects, forms, topics, teachers))
            # Słowo potoczne ze słownika („obiegówka”) zamienione na nazwę z tytułu aktu: wyszukiwanie trafiło w temat,
            # a weryfikator zaniża ocenę takich par.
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
        fallback = _fallback_text(card, teachers, subjects, forms, topics, fee, r, repeat)
        deadline = max(MIN_DEADLINE, ANSWER_BUDGET - (time.perf_counter() - started)) if fallback else None
        try:
            messages = answer_messages(asked, day, cohort, listed, info.periods, leads, texts)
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
                    # Odpowiedź pomija co najmniej połowę przedmiotów wspólnych semestru: zamiast niej lista z danych
                    # karty — bez drugiej odpowiedzi modelu.
                    checked.text = program_summary(card, exams=r.exams)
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
                # Formularz spoza wykazu, który przetrwał poprawkę, wypada; bez nazwy z wykazu — nazwa na końcu.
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
        # Model myli czasem „podstawa: brak” z odpowiedzią przeczącą (z potwierdzonym cytatem). Odmową jest dopiero
        # „brak” bez cytatów albo z tekstem odmowy.
        refused = draft.podstawa == "brak" and (not response.citations or legaltext.refusal(checked.text))
        data_cards = any(item is not None for item in (card, subjects, forms, topics, teachers))
        if data_cards and not response.citations:
            # Odpowiedź z danych magazynu studiów (osobne karty w aplikacji), bez przepisu — nigdy odmowa. Tekst modelu,
            # który mimo kart odmawia, zastępuje odpowiedź z danych karty.
            refused = False
            response.text = checked.text
            if legaltext.refusal(legaltext.first_sentence(checked.text)) and (
                    summary := _card_summary(card, teachers)):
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
        if reference and response.kind == "odpowiedz":
            response.text = f"{reference}\n\n{response.text}"
        response.citations, response.related = split_related(response.citations, result.hits + result.context)
        response.seconds = clock.laps
        return response

    def _clarified(self, clarification: Clarification, question: str, asked: str, day: date, cohort: str | None,
                   clock: Clock, notes: list[str] | None = None, program: ProgramCard | None = None) -> Response:
        """Dopytanie z przyciskami wyboru (bez wyszukiwania i odpowiedzi modelu)."""
        notes = list(notes or [])
        if asked != question and not any(note.startswith("Pytanie rozumiane") for note in notes):
            notes.append(f"Pytanie rozumiane jako: „{asked}”.")
        steps = [Step("analiza", "Analiza pytania", notes + [f"Brakuje parametru, od którego zależy odpowiedź "
                                                             f"({clarification.reason}) — dopytanie zamiast zgadywania."])]
        response = Response("dopytanie", clarification.text, question, day, cohort, asked=asked, notes=notes,
                            steps=steps, program=program, choices=clarification.choices,
                            clarify_reason=clarification.reason)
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
        step("szkic", "Szkic odpowiedzi", [], legaltext.without_markers(PERIOD_TAG.sub("", draft.odpowiedz)).strip())
        if progress:
            progress("etap", {"nazwa": "sprawdzanie"})
        checked = check(draft, listed, context, leads, targeted)
        step("kontrola", "Sprawdzenie cytatów i liczb", _check_details(checked, listed))
        for _ in range(self.repairs):
            # Same braki na liście zajęć semestru nie warte drugiej odpowiedzi modelu: pełną listę pokazuje tabela.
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
        """Pytanie o stypendium socjalne z kwotą dochodu: tabela progów dochodu z porozumienia obowiązującego w tym
        dniu trafia do przepisów dla modelu, jeśli wyszukiwanie jej nie znalazło (answering/hints.py)."""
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
                group: str | None = None, faculty: str | None = None,
                concepts: tuple[str, str] | None = None) -> tuple[SearchResult, list[list[Hit]]]:
        """Wyniki wyszukiwania i — przy pytaniu porównawczym — najlepsze wyniki każdego okresu (po kolei). `group`:
        grupa osób z profilu studiów (gdy pytanie jej nie wskazuje); `faculty`: wydział osoby pytającej;
        `concepts`: dwa porównywane pojęcia („czym różni się A od B”)."""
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
        pair = concepts if concepts is not None else concept_pair(question)
        if self.decompose and pair:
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


SHARED_TOP = 3  # przepis aktu wśród tylu pierwszych wyników każdego pojęcia: akt opisuje oba


def prefer_shared_work(merged: SearchResult, parts: list[SearchResult]) -> SearchResult:
    """Wyniki z aktu, którego przepisy są wśród `SHARED_TOP` pierwszych wyników obu pojęć, na początek (w dotychczasowej
    kolejności); bez takiego aktu — bez zmian. Z kilku takich aktów — ten z najwyższą sumą ocen rerankera."""
    tops = [part.hits[:SHARED_TOP] for part in parts]
    shared = [work for work in dict.fromkeys(hit.entry.work for hit in tops[0])
              if all(any(hit.entry.work == work for hit in top) for top in tops[1:])]
    if not shared:
        return merged
    best = max(shared, key=lambda work: sum(max(hit.score for hit in top if hit.entry.work == work) for top in tops))
    merged.hits.sort(key=lambda hit: hit.entry.work != best)
    return merged


FAR_RANK = 20  # przepis cytowany z tak dalekiej pozycji wyszukiwania jest poboczny
FAR_GAP = 15  # przy co najmniej 3 cytatach: ostatni w rankingu, o tyle pozycji za najlepszym, jest poboczny


def related_indexes(ranks: list[int]) -> set[int]:
    """Które cytaty (indeksy) są poboczne — „Zobacz też” zamiast podstawy prawnej — według pozycji cytowanych
    przepisów w wynikach wyszukiwania: pozycja co najmniej FAR_RANK albo — przy co najmniej 3 cytatach — ostatni
    z nich, gdy jest ponad FAR_GAP pozycji za najlepszym. Najlepszy cytat zawsze zostaje."""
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
                   reading: Any = None, repeat: bool = False) -> str | None:
    """Odpowiedź z danych bez modelu (model nie odpowiedział w czasie): wyliczenie opłaty, prowadzący, plan semestru,
    karta przedmiotu, zagadnienia albo formularz; None — pytanie bez takich danych (czekamy na model)."""
    if fee is not None and fee.expected:
        return (f"Wyliczenie opłaty za powtarzanie: {'; '.join(fees.calculation(fee))}. Opłatę ustala się jako liczbę "
                "godzin zajęć × stawkę godzinową z zał. 4 do zarządzenia o wysokości opłat (§ 16 zasad pobierania "
                "opłat); decyzję wydaje dziekan.")
    if fee is not None:
        return None
    if text := quick.fallback(card, teachers, None, None, None, reading, repeat):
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
    if card is not None:
        return program_summary(card)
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
        # warianty do wyboru jako opcje (`avoid`).
        semester = card.semester is not None and card.plan is not None
        options = [option.name[len(slot):].strip(" -–:") if (slot := card.plan.slot(option)) else option.name
                   for option in card.options] if semester else []
        found.append(hints.Hint("program", program_text(card, brief=semester), 0, lead=card.program.profile or "",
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
    """Poprawiona wersja zastępuje pierwszą, gdy ma mniej problemów, albo tyle samo i nie gubi potwierdzonych cytatów."""
    if len(repaired.to_repair) != len(first.to_repair):
        return len(repaired.to_repair) < len(first.to_repair)
    confirmed = {number for number, quote in first.citations.items() if quote}
    return confirmed <= {number for number, quote in repaired.citations.items() if quote}


def _repair_request(checked: Checked) -> str:
    problems = "\n".join(f"- {problem}" for problem in checked.to_repair)
    return ("W odpowiedzi są problemy:\n" + problems + "\nPopraw je: używaj tylko przepisów z listy, przepisuj "
            "liczby dokładnie z cytowanych przepisów i nie używaj form zdradzających płeć. Zwróć cały obiekt JSON.")


def _wording(hit: Hit) -> tuple[str, str, str]:
    return hit.entry.work, hit.entry.unit, hit.entry.text


def _period_leads(periods: list[Period], by_period: list[list[Hit]],
                  listed: list[Source]) -> list[tuple[Period, list[Source]]]:
    """Dla każdego porównywanego okresu przepisy z listy, które najlepiej pasowały w wyszukiwaniu tego okresu
    i obowiązywały w nim."""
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

    def named(number: int) -> str | None:
        source = by_number.get(number)
        return f"„{card_titles(source.hit.entry, source.title)[0]}”" if source else None

    confirmed = sum(1 for quote in checked.citations.values() if quote)
    details = [f"Potwierdzone cytaty: {confirmed} z {len(checked.citations)} wskazanych przepisów."
               if checked.citations else "Szkic nie wskazuje żadnego przepisu."]
    for problem in checked.to_repair:
        short = legaltext.named_references(problem, named).split(": ", 1)[0].split(" — ", 1)[0]
        details.append(f"Do poprawy: {short}.")
    if checked.citations and not checked.to_repair:
        details.append("Liczby i odwołania zgadzają się z cytowanymi przepisami.")
    return details


__all__ = ["Assistant", "Citation", "Response", "Step", "concept_pair", "course_key", "merge", "prefer_shared_work",
           "related_indexes", "split_related"]
