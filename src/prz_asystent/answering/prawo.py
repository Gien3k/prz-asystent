"""Droga prawna i odpowiedź pisana przez model (reports/plan-prawdziwe-ai.md, 6.1): potok wydzielony z dawnego
`Assistant._answer` bez zmian treści — analiza pytania (dzień stanu prawnego, rocznik, podział pytania), wyszukiwanie
przepisów obowiązujących w tym dniu, dopytanie o rocznik, odpowiedź Bielika (JSON z dosłownymi cytatami), kontrole
i jedna prośba o poprawkę, ostrzeżenia z metadanych (zasada A9: główne polecenie, wyszukiwanie i kontrole bajt w bajt).

`DrogaPrawna` to klasa bazowa `Assistant`: korzysta z jego zasobów (`llm`, `searcher`, `programs`, `metadata`,
`verifier`), które testy podmieniają po utworzeniu asystenta. Operacje rozmowy (`dialog/operacje.py`) wołają ją dla
pytań o przepisy i dla opisu sekcji karty przedmiotu przez model.
"""

from __future__ import annotations


import time
from concurrent.futures import Future, ThreadPoolExecutor
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from typing import Any, Literal

from ..dialog import redakcja, render
from ..dialog.state import ConversationState
from ..llm import LLMError
from ..retrieval.search import Clock, Hit, SearchResult, expanded_query
from . import hints, legaltext
from .checks import (PERIOD_TAG, PROGRAMME_CONFLICT, SEMESTER_LIST, Checked, check, missing_amounts,
                     semester_missing, strip_course_rules, strip_foreign_forms, warnings)
from .clarify import Choice, Clarification, form_choices, speciality_choices, variant_switches
from .people import TeachersCard, teachers_data, teachers_hint, teachers_summary
from .prompt import (ComparisonDraft, Draft, Source, answer_messages, card_titles, covered, partial_string,
                     people_heading, sources)
from ..profile import Profile
from ..programs.match import mentioned_programs, studies
from . import fees
from .question import Period, QuestionInfo, Turn, analyze, compare, comparison_topic, polish_date, said
from .faculty import (FormsCard, TopicsCard, faculty_of, forms_data, forms_hint, missing_form, topics_data,
                      topics_hint)
from .studies import ProgramCard, current_semester, program_summary, program_text, programme_rivals
from .odczyt import comparison as comparison_periods, concept_pair, read, section_reading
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
    understood: str | None = None  # „Rozumiem: …” nad odpowiedzią (prośba łączona albo przyjęte założenie)
    parts: int = 1  # pytanie łączone: liczba części



@dataclass
class Przejscie:
    """Zmiana ramy od poprzedniej tury — pytanie dla drogi prawnej idzie „na świeżo” (metryczka programu raz)."""

    new_frame: bool = False


@dataclass
class ZapytaniePrawne:
    """Pytanie dla drogi prawnej od operacji rozmowy: te pola, które `_answer` czyta z rozstrzygnięcia tury."""

    question: str  # wiadomość osoby
    text: str  # pytanie dla drogi prawnej (w pierwszej turze — w brzmieniu osoby)
    reading: Any  # flagi pytania (te same wzorce kart co dotąd)
    state: ConversationState
    turn_profile: Profile | None = None
    studies: Any = None
    cohort: str | None = None
    fresh: bool = True
    route: str = "przepisy"
    act: Any = None
    courses: list[Any] | None = None
    people: list[tuple[str, str, str]] | None = None
    where: str | None = None
    assumed: dict[str, str] = field(default_factory=dict)
    transition: Any = None
    problems: list[str] = field(default_factory=list)


class DrogaPrawna:
    """Potok odpowiedzi z przepisów (metody dawnego `Assistant`, bez zmian treści)."""

    # --- wejścia dla operacji rozmowy (dialog/operacje.py)

    def odpowiedz_przepisy(self, z: Any, zs: Any) -> Response:
        """Operacja „przepisy”: dotychczasowy potok z pytaniem z zadania (w pierwszej turze — w brzmieniu osoby,
        z analizą pytania uruchomioną razem z rozumieniem)."""
        from ..dialog.state import Act

        text = (z.pytanie or zs.wiadomosc).strip()
        if text != zs.wiadomosc and _periods_only(text, zs.wiadomosc, zs.dzien):
            text = zs.wiadomosc  # model zmienił tylko porównywane okresy — zostaje brzmienie osoby (jej okresy)
        state = replace(zs.stan, turn=zs.stan.turn + 1, subject=z.podmiot, frame=z.rama)
        own = z.podmiot.mode != "other_person" or getattr(z, "ja", False)
        request = ZapytaniePrawne(zs.wiadomosc, text, read(text), state, zs.profil if own else None,
                                  cohort=zs.rocznik or getattr(z, "rocznik", None), act=Act("przepisy", topic=text[:200]),
                                  transition=Przejscie())
        early = zs.wczesna if text == zs.wiadomosc else None
        return self._answer(request, zs.dzien, zs.rocznik, zs.historia, zs.postep, early, zs.profil)

    def opis_karty(self, made: Any, z: Any, zs: Any) -> Any:
        """Sekcja karty przedmiotu („jak zaliczyć…”, literatura, treści) opisana przez model z kontrolami, jak dotąd;
        model po czasie albo z błędem — wynik operacji bez tekstu (redakcja składa go z danych karty)."""
        from ..dialog.state import Act

        subjects = made.karty.subjects
        item = subjects.cards[0]
        section = {"zaliczenie": "zaliczenie", "literatura": "literatura", "tresci": "treści",
                   "wymagania": "wymagania"}.get(z.aspekt or "")
        act = Act("przedmiot", topic=section)
        text = (zs.wiadomosc if z.pierwsza_tura else (zs.rozumiem or zs.wiadomosc)).strip()
        reading = section_reading(text, section)
        state = replace(zs.stan, turn=zs.stan.turn + 1, subject=z.podmiot, frame=z.rama)
        from ..dialog.operacje import row_studies

        request = ZapytaniePrawne(zs.wiadomosc, text, reading, state,
                                  zs.profil if z.podmiot.mode == "self" else None,
                                  studies=row_studies(item.program, self.programs, z.rama.speciality),
                                  cohort=None, fresh=False, route="dane", act=act,
                                  courses=[card.course for card in subjects.cards], transition=Przejscie())
        response = self._answer(request, zs.dzien, zs.rocznik, zs.historia, zs.postep, None, zs.profil)
        if response is None or response.kind in ("blad",):
            return made
        from ..dialog.operacje import Karty

        return replace(made, tekst=response.text, odpowiedz=response,
                       karty=Karty(subjects=response.subjects or subjects))

    def odpowiedz_oplata(self, fee: fees.FeeCase, day: date) -> Response:
        """Opłata za powtarzanie wyliczona z planu i stawki: tekst i przepisy (§ 16, zał. 4, § 18a) z kodu, bez
        modelu i bez wyszukiwania (przepisy wyliczenia dokłada `_add_fee_rules`)."""
        result = SearchResult("", day, fee.cycle, [], [], [], [], [], None, {})
        self._add_fee_rules(fee, result, day)
        listed = sources(result, self.searcher.catalog.titles)
        made = fee_answer(fee, listed) or fee_explanation(fee, listed)
        response = Response("odpowiedz", "", "", day, fee.cycle, sources=listed, fee=fee, instant=True)
        by_number = {source.number: source for source in listed}
        response.text = made[0]
        response.citations = [Citation(by_number[number], None) for number in made[1]]
        response.warnings = warnings([citation.source for citation in response.citations], day, fee.cycle,
                                     self.metadata, self.searcher.catalog)
        return response

    # --- odpowiedź na jedną intencję

    def _answer(self, res: Any, selected: date, cohort: str | None, history: list[Turn] | None,
                progress: Progress | None, early: Future | None = None,
                account: Profile | None = None) -> Response:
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
        try:
            if early is not None and asked == question:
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
        # Karty danych przychodzą z operacji rozmowy (zadania modelu), a nie z odczytu tekstu pytania (zasada A1): droga
        # prawna dostaje najwyżej przedmioty, których sekcję karty opisuje (`opis_karty`).
        fee: fees.FeeCase | None = None
        card: ProgramCard | None = None
        teachers: TeachersCard | None = None
        forms: FormsCard | None = None
        topics: TopicsCard | None = None
        subjects: Subjects | None = None
        if res.courses and not res.fresh:
            subjects = subject_cards(asked, self.programs, found_studies, courses=res.courses,
                                     intents=r.subject_intents)
        if not info.periods and self.decompose and r.concept:
            info.subquestions = []  # zamiast podziału z analizy: każde z porównywanych pojęć osobno
            info.notes.append(f"Porównanie pojęć: „{r.concept[0]}” i „{r.concept[1]}” — każde wyszukuję osobno.")
        steps: list[Step] = []

        def step(stage: str, title: str, details: list[str], text: str | None = None) -> None:
            steps.append(Step(stage, title, [detail for detail in details if detail], text))
            report("krok", steps[-1].data())

        step("analiza", "Analiza pytania", _analysis_details(notes + info.notes, info, day, cohort, problems))
        repeat = False
        if subjects is not None:
            # Karta przedmiotu od razu do aplikacji — zanim model napisze tekst.
            report("karty", {"odpowiedz": Response("odpowiedz", "", question, day, cohort, asked=asked, subjects=subjects)})
        report("etap", {"nazwa": "wyszukiwanie", "dzien": polish_date(day), "okresy": len(info.periods)})
        result, by_period = self._search(asked, info, day, cohort, profile.group if profile is not None else None,
                                         faculty, r.concept)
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
    if text := _data_text(card, teachers, None, None, None, reading, repeat):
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
        return (f"Formularz: „{forms.forms[0].shown}” — do pobrania ze strony wydziału (link na karcie „Formularze” "
                "poniżej).")
    if card is not None:
        return program_summary(card)
    return None


def _periods_only(rewritten: str, text: str, day: date) -> bool:
    """Pytanie samodzielne od modelu zmienia okresy, które osoba nazwała sama („w 2024 i 2025 roku” → „2024/2025
    w porównaniu do 2023/2024”), a nie dodaje treści z rozmowy — zostaje brzmienie osoby (okresy z jej słów)."""
    from .question import adds_topic

    own = comparison_periods(text, day)
    return bool(own) and comparison_periods(rewritten, day) != own and not adds_topic(rewritten, text)


def fee_answer(fee: fees.FeeCase, listed: list[Source]) -> tuple[str, list[int]] | None:
    """Wyliczenie opłaty za powtarzanie i numery przepisów z listy (zasada, stawki, decyzja dziekana)."""
    if not fee.expected or not fee.rate:
        return None
    lines = fees.calculation(fee)
    if fee.asked_hours:
        # Liczba powtarzanych godzin z wiadomości (np. same wykłady) — ta kwota jest odpowiedzią; cały przedmiot obok.
        lines = [f"{fee.asked_hours} godz. × {fee.rate:g} zł = {fee.expected[0]} zł"] + [
            f"dla porównania cały przedmiot: {line}" for line in lines]
    table = next((s.number for s in listed if fee.rates is not None
                  and s.hit.entry.provision == fee.rates.entry.provision), 0)
    rule = next((s.number for s in listed if s.hit.entry.work == "zasady-oplat" and s.hit.entry.unit == "§16"), 0)
    dean = next((s.number for s in listed if s.hit.entry.work == "zasady-oplat" and s.hit.entry.unit == "§18a/ust1"), 0)

    def ref(number: int) -> str:
        return f" [{number}]" if number else ""

    text = ("Opłata za powtarzanie zajęć:\n" + "\n".join(f"- {line}" for line in lines)
            + f"\n\nZasada: liczba godzin powtarzanych zajęć × stawka godzinowa{ref(rule)}. Stawka dla cyklu "
            f"{fee.cycle}: {fee.rate:g} zł za godzinę{ref(table)}. Wysokość indywidualnej opłaty określa "
            f"dziekan{ref(dean)}; opłata nie zależy od punktów ECTS.")
    return text, [number for number in (rule, table, dean) if number]


def fee_explanation(fee: fees.FeeCase, listed: list[Source]) -> tuple[str, list[int]]:
    """Opłata bez kwoty: zasada (§ 16) i stawka wydziału albo stawki wszystkich wydziałów; dla cykli 2019/2020
    i 2020/2021 — zasada proporcjonalności; na studiach niestacjonarnych kwotę ustala dziekan (§ 18a ust. 1)."""
    def number(work: str, unit: str) -> int:
        return next((s.number for s in listed if s.hit.entry.work == work and s.hit.entry.unit == unit), 0)

    def ref(value: int) -> str:
        return f" [{value}]" if value else ""

    rule, dean = number("zasady-oplat", "§16"), number("zasady-oplat", "§18a/ust1")
    table = next((s.number for s in listed if fee.rates is not None
                  and s.hit.entry.provision == fee.rates.entry.provision), 0)
    old = next((s.number for s in listed if s.hit.entry.work == "oplaty-powtarzanie"), 0)
    ects = " Opłata nie zależy od punktów ECTS — liczą się godziny zajęć." if fee.ects_in_question else ""
    if fee.cycle in fees.OLD_CYCLES:
        text = (f"Dla cyklu {fee.cycle} opłatę za powtarzanie zajęć ustala się według zasad ustalania opłat za "
                f"powtarzanie zajęć: {fees.OLD_FORMULA}{ref(old)}. Wysokość opłaty określa dziekan{ref(dean)}.")
        return text + ects, [value for value in (old, dean) if value]
    principle = f"Opłata za powtarzanie zajęć to liczba godzin powtarzanych zajęć × stawka godzinowa{ref(rule)}."
    if fee.form == "niestacjonarne":
        text = (f"{principle} Na studiach niestacjonarnych zarządzenie o wysokości opłat nie podaje stawki godzinowej "
                f"za powtarzanie zajęć (zał. 4 dotyczy studiów stacjonarnych) — kwotę ustala dziekan{ref(dean)}.")
    elif fee.rate is not None:
        text = (f"{principle} Stawka dla cyklu {fee.cycle} ({fee.faculty}): {fees.money(fee.rate)} zł za "
                f"godzinę{ref(table)}. Kwotę policzysz, mnożąc tę stawkę przez liczbę godzin powtarzanego przedmiotu "
                f"z planu studiów (karta przedmiotu albo USOS). Wysokość opłaty określa dziekan{ref(dean)}.")
    elif fee.rates is not None:
        listing = "\n".join(f"- {name} — {fees.money(rate)} zł" for name, rate in fee.rates.faculties.items())
        text = (f"{principle} Stawki za godzinę w cyklu {fee.cycle}{ref(table)}:\n{listing}\n\nKwota to liczba "
                f"godzin przedmiotu × stawka Twojego wydziału; wysokość opłaty określa dziekan{ref(dean)}.")
    else:
        text = f"{principle} Dla cyklu {fee.cycle} w bazie nie ma stawek godzinowych; opłatę określa dziekan{ref(dean)}."
    return text + ects, [value for value in (rule, table, dean) if value]


def _data_text(card: ProgramCard | None, teachers: TeachersCard | None, subjects: Subjects | None,
               forms: FormsCard | None, topics: TopicsCard | None, reading: Any = None, repeat: bool = False,
               own: bool = True) -> str | None:
    """Tekst z danych kart (szablony redakcji): odpowiedź natychmiastowa albo awaryjna (model po czasie)."""
    if teachers is not None and (text := redakcja.teachers_answer(teachers,
                                                                  bool(getattr(reading, "consultations", False)))):
        return text
    if card is not None and (text := redakcja.semester_answer(card, bool(getattr(reading, "exams", False)), repeat,
                                                              own)):
        return text
    if subjects is not None and subjects.intents == ["prowadzący"] and (
            text := redakcja.subject_teachers_answer(subjects)):
        return text
    if topics is not None and (text := redakcja.topics_answer(topics)):
        return text
    if forms is not None and (text := redakcja.forms_answer(forms)):
        return text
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
