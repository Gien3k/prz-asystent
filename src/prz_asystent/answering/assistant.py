"""Odpowiedź na pytanie (reports/plan-prawdziwe-ai.md): tura rozmowy w `dialog/tura.py` — rozumienie (model albo
pamięć szkieletów, przycisk bez modelu), ugruntowanie, operacje z rejestru, pamięć rozmowy — i tekst z redakcji.

Droga prawna (analiza pytania, wyszukiwanie przepisów, odpowiedź Bielika z cytatami i kontrolami) jest w
`answering/prawo.py` bez zmian treści; operacja „przepisy” i opis sekcji karty przedmiotu idą przez nią.

Prośba łączona (do trzech zadań) dostaje odpowiedź z każdego zadania: karty wszystkich wyników razem, tekst — jedna
część na wynik, przy przepisach akapit z danych obok odpowiedzi z cytatami.
"""

from __future__ import annotations

import time
from concurrent.futures import Future
from dataclasses import replace
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from ..config import Settings
from ..dialog import narrator, redakcja, render, suggest
from ..dialog.jezyk import person_lemmas
from ..dialog.linker import linker_for
from ..dialog.operacje import Wynik, Zasoby
from ..dialog.state import ConversationState, Subject, course_key, frame_of, from_json, rehydrate  # noqa: F401
from ..dialog.tura import Tura, obsluz
from ..dialog.ugruntowanie import profile_studies
from ..llm import LLMClient
from ..profile import Profile
from ..retrieval.encoders import Reranker
from ..retrieval.search import Hit, Searcher
from ..studia.store import Studia, krk_fetcher
from ..versions.store import DB_PATH
from .checks import Metadata, strip_own_profile, warnings
from .prawo import (_POOL, _YEAR, FAILURE, HISTORY_TURNS, SMALL_TALK, Citation, DrogaPrawna, Progress,  # noqa: F401
                    Response, Step, _better, _check_details, merge, prefer_shared_work, related_indexes, split_related)
from .odczyt import concept_pair  # noqa: F401  (zgodność wsteczna: testy porównań pojęć)
from .prompt import Source
from .question import Turn, analyze

CARDS = ("program", "teachers", "fee", "forms", "topics", "tool")


class Assistant(DrogaPrawna):
    def __init__(self, searcher: Searcher | None = None, llm: LLMClient | None = None,
                 settings: Settings | None = None, db_path: Path = DB_PATH, decompose: bool = True,
                 repairs: int = 1, metadata: Metadata | None = None) -> None:
        settings = settings or Settings()
        self.settings = settings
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
        # Pamięć szkieletów (szybki pas, dialog/pamiec.py): wiadomości o kształcie już zrozumianym przez model — bez
        # wywołania modelu; nietrafione z wynikiem modelu do dziennika (tylko z prawdziwym modelem).
        from ..dialog import pamiec

        self.memory: Any = pamiec.load()
        self.memory.log = isinstance(self.llm, LLMClient) and settings.memory_log
        self.backfill = None
        if settings.krk_on_demand and settings.krk_backfill:
            from ..studia.dociaganie import Backfill

            self.backfill = Backfill(self.programs)

    # --- tura rozmowy

    def ask(self, question: str, day: date | None = None, cohort: str | None = None,
            history: list[Turn] | None = None, progress: Progress | None = None,
            profile: Profile | None = None, chosen: bool = False, instant: bool = True,
            state: ConversationState | dict | None = None, action: dict | None = None) -> Response:
        """Odpowiedź na wiadomość według stanu prawnego na `day` (domyślnie dziś). `state`: stan rozmowy z poprzedniej
        odpowiedzi (`Response.state` albo JSON z aplikacji); `action`: akcja przycisku (łatka stanu — wtedy `question`
        to tylko napis przycisku); `profile`: profil studiów z USOS; `progress(zdarzenie, dane)`: etapy, karty i szkic
        dla aplikacji; `history`: wcześniejsze wymiany (dawne rozmowy bez stanu — tylko do bloku kontekstu);
        `chosen`, `instant`: zgodność wsteczna (przycisk z pełnym pytaniem to zwykła wiadomość)."""
        account = profile if profile is not None and profile.wlaczony else None
        selected = day or date.today()
        started = time.perf_counter()
        mine = profile_studies(account, self.programs, cohort)
        current = self.conversation(state, history, account, selected, mine)
        early = self._early_analysis(current, question, action, selected)
        zasoby = Zasoby(self, selected, account, mine, history, progress, current, cohort, question, wczesna=early)
        turn = obsluz(current, question, action, zasoby, linker_for(self.programs), self.llm, self.memory)
        response = self._response(turn, zasoby, current, question, selected, cohort, mine)
        return self._finish(turn, response, account, started)

    def conversation(self, state: ConversationState | dict | None, history: list[Turn] | None,
                     profile: Profile | None, day: date, mine: Any = None) -> ConversationState:
        """Stan rozmowy: z poprzedniej odpowiedzi albo z JSON od klienta (po sprawdzeniu kluczy w magazynie); bez stanu
        — nowa rozmowa z ramą z profilu, a ostatnie wymiany z historii trafiają do bloku kontekstu modelu."""
        if isinstance(state, ConversationState):
            return state
        if isinstance(state, dict):
            parsed = from_json(state)
            if parsed is not None:
                return rehydrate(parsed, self.programs, self.searcher.catalog, person_lemmas())
        fresh = ConversationState()
        if mine is not None and mine.name:
            fresh = ConversationState(subject=Subject("self"), frame=frame_of(mine, "profil"))
        if history:
            fresh = replace(fresh, turn=len(history), history=tuple(
                (turn.question[:200], "wcześniejsza wymiana") for turn in history[-HISTORY_TURNS:])[-2:])
        return fresh

    def _early_analysis(self, current: ConversationState, question: str, action: dict | None,
                        day: date) -> Future | None:
        """Pierwsza tura wiadomości pisanej: analiza pytania prawnego startuje razem z rozumieniem (zapytania drogi
        prawnej w brzmieniu osoby — te same co dotąd)."""
        if action or not isinstance(self.llm, LLMClient) or current.turn > 0:
            return None
        return _POOL.submit(analyze, self.llm, question, day)

    # --- odpowiedź z wyników tury

    def _response(self, turn: Tura, zasoby: Zasoby, before: ConversationState, question: str, day: date,
                  cohort: str | None, mine: Any) -> Response:
        ctx = redakcja.Kontekst(before, before.turn, frame_of(mine, "profil") if mine is not None and mine.name
                                else None, self.programs)
        understanding = self._understanding_step(turn)
        if turn.akt != "prosba":
            text, choices = redakcja.act_text(turn.akt, ctx)
            kind = "dopytanie" if turn.akt in ("niejasne", "niezrozumiale", "korekta") else "odpowiedz"
            return Response(kind, text, question, day, cohort, asked=turn.rozumiem or question, instant=True,
                            choices=choices, steps=[understanding], clarify_reason=turn.akt if kind == "dopytanie"
                            else "")
        results = turn.wyniki
        legal = next((result.odpowiedz for result in results if result.odpowiedz is not None
                      and result.co == "przepisy"), None)
        if zasoby.postep is not None and any(not result.karty.puste for result in results):
            preview = Response("odpowiedz", "", question, day, cohort)
            self._cards(preview, results)
            zasoby.postep("karty", {"odpowiedz": preview})
        text = redakcja.compose(results, ctx)
        narration = None
        if isinstance(self.llm, LLMClient) and narrator.applies(self.settings.narrator, turn.zrodlo, results):
            # Karty poszły już do aplikacji; tekst z danych przez narratora, a tekst drogi prawnej obok bez zmian.
            data = [result for result in results if not result.tekst_modelu]
            draft = redakcja.compose(data, ctx)
            narration = narrator.narrate(self.llm, question, turn.rozumiem, data, draft)
            rest = redakcja.compose([result for result in results if result.tekst_modelu], ctx)
            text = narration.tekst + (f"\n\n{rest}" if rest else "")
        if legal is not None:
            response = replace(legal, question=question, text=text, steps=list(legal.steps), notes=list(legal.notes),
                               problems=list(legal.problems), choices=list(legal.choices))
        else:
            response = Response("odpowiedz", text, question, day, cohort, asked=turn.rozumiem or question)
        self._cards(response, results)
        for result in results:
            if result.odpowiedz is not None and result.odpowiedz is not legal:
                response.citations += list(result.odpowiedz.citations)
                response.sources += [source for source in result.odpowiedz.sources if source not in response.sources]
                response.warnings += [item for item in result.odpowiedz.warnings if item not in response.warnings]
                response.steps += list(result.odpowiedz.steps)
            if result.co in ("kalkulator",) and result.zrodla:
                listed = [Source(number, Hit(entry, 0.0, "narzędzie", required=True),
                                 self.searcher.catalog.titles.get(entry.work, entry.work))
                          for number, entry in enumerate(result.zrodla, start=len(response.sources) + 1)]
                response.sources += listed
                response.citations += [Citation(source, None) for source in listed]
                response.warnings += warnings(listed, day, cohort, self.metadata, self.searcher.catalog)
            response.notes += [note for note in result.notatki if note not in response.notes]
            response.choices += [choice for choice in (result.dopytanie.choices if result.dopytanie else [])
                                 + result.przyciski if choice not in response.choices]
            response.choices += [_assumption_choice(item) for item in result.zalozenia if item.akcja]
        response.notes = list(turn.uwagi) + response.notes
        statuses = {result.status for result in results}
        if statuses == {"dopytanie"}:
            response.kind = "dopytanie"
            response.clarify_reason = next((result.dopytanie.reason for result in results if result.dopytanie), "")
        elif legal is not None and legal.kind in ("odmowa", "blad") and len(results) == 1:
            response.kind = legal.kind
        elif legal is not None and legal.kind == "dopytanie" and len(results) == 1:
            response.kind = "dopytanie"
        else:
            response.kind = "odpowiedz"
        response.instant = legal is None and not any(result.tekst_modelu and result.odpowiedz is not None
                                                     for result in results)
        response.parts = len(results)
        if response.cohort is None:
            # Rocznik użyty w odpowiedzi z danych: rama pierwszego zadania o danych (z wiadomości, rozmowy albo profilu).
            response.cohort = next((result.zadanie.rama.cycle for result in results if result.zadanie is not None
                                    and result.co != "przepisy" and result.zadanie.rama.cycle), None)
        if narration is not None:
            response.steps.insert(0, Step("redakcja", "Redakcja tekstu", [
                "Narrator (model językowy) nadał brzmienie tekstowi z danych; kontrola wierności: zgodny z faktami."
                if narration.przyjety else "Tekst z szablonu z danych — wersja narratora odrzucona: "
                + "; ".join(narration.problemy[:3]) + "."]))
            response.problems += [f"narrator: {problem}" for problem in narration.problemy]
        response.steps.insert(0, understanding)
        if turn.rozumiem and (len(results) > 1 or any(result.zalozenia for result in results)):
            response.understood = turn.rozumiem  # nad odpowiedzią: prośba łączona albo przyjęte założenie
        response.asked = response.asked or turn.rozumiem or question
        return response

    @staticmethod
    def _cards(response: Response, results: list[Wynik]) -> None:
        for result in results:
            cards = result.karty
            for name in CARDS:
                if getattr(response, name) is None and getattr(cards, name) is not None:
                    setattr(response, name, getattr(cards, name))
            if cards.subjects is not None:
                if response.subjects is None:
                    response.subjects = cards.subjects
                elif cards.subjects is not response.subjects:
                    response.subjects = replace(response.subjects,
                                                cards=response.subjects.cards + cards.subjects.cards)

    @staticmethod
    def _understanding_step(turn: Tura) -> Step:
        source = {"akcja": "Przycisk — akcja na stanie rozmowy, bez modelu językowego.",
                  "pamiec": "Wiadomość o kształcie zrozumianym już przez model (pamięć szkieletów) — bez wywołania "
                            "modelu.",
                  "model": "Model językowy zrozumiał wiadomość (jedno wywołanie); encje, zakres i czas ustalił kod.",
                  "brak": "Bez zrozumienia wiadomości."}[turn.zrodlo]
        details = [source]
        if turn.rozumiem:
            details.append(f"Rozumiem: {turn.rozumiem}")
        for z in turn.zadania:
            details.append(f"Zadanie: {z.co}" + (f" — „{z.wzmianka}”" if z.wzmianka else "")
                           + (f", przesunięcie o {z.rok} r." if z.rok else ""))
        return Step("analiza", "Rozumienie wiadomości", details)

    def _finish(self, turn: Tura, response: Response, profile: Profile | None, started: float) -> Response:
        response.via, response.llm_calls = turn.zrodlo, turn.wywolania
        state = turn.stan
        response.state = state
        last = turn.zadania[0] if turn.zadania else None
        res = SimpleNamespace(state=state, act=state.last_act if last is not None else None)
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


def _assumption_choice(item: Any) -> Any:
    from .clarify import Choice

    label = item.etykieta or "Inaczej"
    return Choice(label, label, item.akcja)


__all__ = ["Assistant", "Citation", "Response", "Step", "concept_pair", "course_key", "merge", "prefer_shared_work",
           "related_indexes", "split_related"]
