"""API i aplikacja webowa asystenta.

Uruchom z katalogu projektu (modele wyszukiwania wczytują się przy starcie, ok. 10–20 s):
  .venv\\Scripts\\python.exe -I -m uvicorn prz_asystent.api.app:create_app --factory --port 8000

Endpointy:
  POST /api/pytanie            odpowiedź w JSON (czeka w kolejce)
  POST /api/pytanie/strumien   to samo jako zdarzenia SSE: kolejka, etap, krok (rozumowanie), szkic, odpowiedz,
                               blad, koniec
  GET  /api/przepis            brzmienie przepisu na dzień
  GET  /api/przepis/historia   kolejne brzmienia przepisu (z `wiersz` — z wycinkiem tabeli dla tego wiersza)
  GET  /api/os-czasu           dni, od których obowiązują nowe teksty dokumentów
  GET  /api/stan               długość kolejki i model
  GET  /dokumenty/{id}         lokalna kopia PDF dokumentu
  GET  /logowanie, /logowanie/powrot, POST /wyloguj   logowanie kontem USOS (gdy LOGIN_REQUIRED=true)
  GET  /api/rozmowy, GET|DELETE /api/rozmowy/{id}, DELETE /api/rozmowy   historia rozmów konta (przy logowaniu)

Pytania podlegają limitowi z jednego adresu albo — przy logowaniu — konta (RATE_LIMIT na RATE_LIMIT_WINDOW_S sekund)
i limitowi kolejki (QUEUE_LIMIT); zalogowana osoba ma w kolejce najwyżej jedno pytanie. Po przekroczeniu API odpowiada
429 albo 503 z komunikatem po polsku i nagłówkiem Retry-After. Bez ważnej sesji API odpowiada 401, a strona główna
pokazuje stronę logowania.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import math
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from ..answering.assistant import Assistant
from ..answering.question import Turn
from ..config import Settings
from ..corpus.sync import HISTORY_START
from ..versions.store import DB_PATH
from ..profile import Profile
from .auth import PROFILE_COOKIE, Login, Usos
from .history import ID, History, new_id
from .limits import RateLimiter, client_key, minutes
from .logbook import Logbook
from .views import (TIMELINE_SLOT, Library, card_preview, cards_json, provision_at, provision_history, response_json,
                    subject_json, teacher_json, timeline,
                    timeline_marks)
from .worker import Job, Worker

STATIC_DIR = Path(__file__).parent / "static"
log = logging.getLogger(__name__)
_ASSET = re.compile(r'"(/static/[^"?]+\.(?:css|js))"')
KEEPALIVE_S = 15  # komentarz SSE co tyle sekund, żeby pośrednicy nie zamykali czekającego połączenia


class Static(StaticFiles):
    """Pliki strony zawsze sprawdzane z serwerem (304, gdy bez zmian), żeby po aktualizacji nie został stary wygląd.
    Wyjątki przeglądarka trzyma bez sprawdzania, także przy odświeżeniu (F5): arkusze i skrypty z odnośnika ze skrótem
    treści („app.css?v=…”, nowa treść to nowy adres) i kroje pisma (nie zmieniają się; nowy krój to nowa nazwa pliku).
    Bez tego przy każdym odświeżeniu tekst rysował się najpierw krojem zastępczym, a po chwili właściwym."""

    def file_response(self, full_path: Any, stat_result: Any, scope: Any, *args: Any, **kwargs: Any) -> Any:
        response = super().file_response(full_path, stat_result, scope, *args, **kwargs)
        lasting = str(full_path).endswith(".woff2") or scope.get("query_string", b"").startswith(b"v=")
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if lasting else "no-cache"
        return response


def versioned_page(name: str) -> str:
    """Strona z odnośnikami do CSS i JS opatrzonymi skrótem ich treści („app.css?v=…”): przeglądarka, która trzyma
    stary arkusz w pamięci podręcznej, po aktualizacji pobierze nowy."""
    html = (STATIC_DIR / name).read_text(encoding="utf-8")

    def stamp(match: re.Match[str]) -> str:
        path = STATIC_DIR / match.group(1).removeprefix("/static/")
        version = hashlib.sha256(path.read_bytes()).hexdigest()[:10] if path.is_file() else "0"
        return f'"{match.group(1)}?v={version}"'

    return _ASSET.sub(stamp, html)


class TurnIn(BaseModel):
    pytanie: str = Field(max_length=1000)
    rodzaj: str = "odpowiedz"
    odpowiedz: str = Field("", max_length=4000)
    dzien: date | None = None  # dzień stanu prawnego wybrany przy tym pytaniu


class ProfileIn(BaseModel):
    wybrany: int | None = Field(None, ge=0, le=10)
    cykl: str | None = Field(None, pattern=r"^(\d{4}/\d{4})?$")  # pusty — powrót do rocznika z USOS
    wlaczony: bool | None = None
    blok: str | None = Field(None, pattern=r"^\d{0,8}$")  # identyfikator bloku (S) z KRK; pusty — bez bloku
    semestr: int | None = Field(None, ge=0, le=12)  # semestr osoby; 0 — wyliczony (USOS albo kalendarz)


def profile_json(profile: Profile, store: Any = None, day: date | None = None) -> dict[str, Any]:
    """Profil dla widoku „Twoje studia”: programy z USOS, wybrany, rocznik (wyliczony albo poprawiony), specjalności
    programu w tym cyklu z magazynu studiów (bez grup przedmiotów do wyboru i części planu), nazwa planu wspólnego
    kierunku bez specjalności, liczba semestrów i semestr wyliczony (etap z USOS albo rocznik i kalendarz USOS)."""
    blocks: dict[str, str] = {}
    plan = semesters = computed = source = None
    studies = profile.studies() if profile.wlaczony else None
    if store is not None and studies is not None:
        try:
            from ..answering.studies import current_semester
            from ..programs.match import studies as resolve

            found = resolve("", store, studies)
            if found.name:
                rows = store.find(found.name, found.level, found.form, found.cycle, code=found.code)
                for row in rows:
                    blocks.update(row.specialities)
                row = next((row for row in rows if row.form == "stacjonarne"), rows[0]) if rows else None
                if row is not None:
                    plan = None if len(row.specialities) > 1 else row.base_name
                    semesters = row.plan_semesters
                # Semestr bez wyboru osoby: etap z USOS (rocznik z USOS) albo z rocznika i kalendarza.
                programme = profile.programme
                usos = programme.semestr if programme is not None and not profile.cycle_override else None
                computed, source = current_semester(replace(found, semester=usos), store, day or date.today())
                source = {"profil": "USOS", "kalendarz": "kalendarz"}.get(source or "")
        except Exception:  # widok profilu nie może zależeć od magazynu
            blocks, plan, semesters, computed, source = {}, None, None, None, None
    return {**profile.to_dict(), "rocznik": profile.cycle, "opis": profile.describe(),
            "bloki": [{"id": ident, "nazwa": name} for ident, name in sorted(blocks.items(), key=lambda item: item[1])],
            "plan_wspolny": plan, "semestry": semesters, "semestr_wyliczony": computed, "semestr_zrodlo": source}


class QuestionIn(BaseModel):
    pytanie: str = Field(min_length=2, max_length=1000)
    dzien: date | None = None
    rocznik: str | None = Field(None, pattern=r"^\d{4}/\d{4}$")
    historia: list[TurnIn] = Field(default_factory=list, max_length=10)
    rozmowa: str | None = Field(None, pattern=ID.pattern)  # rozmowa w historii, do której dopisać wymianę
    wybor: bool = False  # pytanie z dawnego przycisku wyboru (pełne pytanie, bez rozumienia z rozmowy)
    # Stan rozmowy z poprzedniej odpowiedzi (serwer sprawdza każdy klucz w magazynie) i akcja przycisku.
    stan: dict[str, Any] | None = None
    akcja: dict[str, Any] | None = None

    @field_validator("stan", "akcja")
    @classmethod
    def _small(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        import json

        if value is not None and len(json.dumps(value, ensure_ascii=False)) > 16_000:
            raise ValueError("stan rozmowy jest za duży (limit 16 kB)")
        return value

    @field_validator("dzien")
    @classmethod
    def _within_history(cls, day: date | None) -> date | None:
        if day is not None and not HISTORY_START <= day <= date.today() + timedelta(days=3 * 365):
            raise ValueError(f"stan prawny jest dostępny od {HISTORY_START.isoformat()} do trzech lat naprzód")
        return day


def create_app(assistant: Assistant | None = None, db_path: Path = DB_PATH, logbook: Logbook | None = None,
               settings: Settings | None = None, usos: Usos | None = None) -> FastAPI:
    config = settings or Settings()
    limiter = RateLimiter(config.rate_limit, config.rate_limit_window_s)
    login = Login(config, usos) if config.login_required else None
    # Historia jest przypisana do konta, więc działa tylko przy logowaniu (wspólny adres to nie jedna osoba).
    chats = (History(config.history_db, config.history_days, config.history_limit, wal=config.history_wal)
             if login else None)
    active: dict[str, Job] = {}  # konto → jego pytanie w kolejce
    # Strona logowania dostaje znaczniki osi czasu z bazy przy starcie (lifespan), więc oś nie starzeje się z kodem.
    login_page = versioned_page("logowanie.html")
    pages = {"index.html": versioned_page("index.html"), "logowanie.html": login_page}

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        helper = assistant or Assistant()
        library = Library(db_path, helper.searcher.catalog.short)
        book = logbook or Logbook()

        def answer(job: Job) -> dict[str, Any]:
            # Profil studiów (USOS) tylko, gdy jest: asystenci bez tego argumentu (testy) działają jak wcześniej.
            extra: dict[str, Any] = {"profile": job.profile} if job.profile is not None else {}
            if job.chosen:
                extra["chosen"] = True
            if job.state is not None:
                extra["state"] = job.state
            if job.action is not None:
                extra["action"] = job.action
            def emit(event: str, data: dict[str, Any]) -> None:
                # Karty danych (obiekt odpowiedzi) wysyłamy od razu jako JSON — zanim model napisze tekst.
                job.emit(event, cards_json(data["odpowiedz"]) if event == "karty" else data)

            response = helper.ask(job.question, job.day, job.cohort, history=job.history, progress=emit, **extra)
            book.write(response)
            data = response_json(response, library)
            if chats is not None and job.owner and job.conversation:
                try:
                    saved = chats.append(job.owner, job.conversation, job.question,
                                         job.day.isoformat() if job.day else None, data)
                    if saved:  # także wcześniejsza rozmowa z tym samym pytaniem, którą ta odpowiedź zastąpiła
                        data["rozmowa"] = saved
                except Exception:  # odpowiedź jest ważniejsza niż jej zapis w historii
                    log.exception("Nie udało się zapisać rozmowy w historii")
            return data

        app.state.assistant, app.state.library = helper, library
        app.state.timeline = timeline(db_path, library.short)
        pages["logowanie.html"] = login_page.replace(TIMELINE_SLOT, timeline_marks(app.state.timeline), 1)
        app.state.worker = Worker(answer)
        yield
        app.state.worker.stop()
        if login is not None:
            await login.usos.close()

    app = FastAPI(title="Asystent regulaminów PRz", lifespan=lifespan)

    def account(request: Request) -> str:
        """Klucz limitów: konto z sesji USOS albo — bez logowania — adres pytającego; bez sesji 401."""
        if login is None:
            return client_key(request, config.trust_forwarded_for)
        found = login.account(request)
        if found is None:
            raise HTTPException(status_code=401, detail="Sesja wygasła. Zaloguj się ponownie.")
        return found

    def profile_of(request: Request) -> Profile | None:
        return login.profile(request) if login is not None else None

    def submit(body: QuestionIn, key: str, profile: Profile | None = None) -> Job:
        worker = app.state.worker
        if worker.waiting >= config.queue_limit:
            raise HTTPException(status_code=503, headers={"Retry-After": "60"},
                                detail="W kolejce czeka teraz zbyt wiele pytań. Spróbuj ponownie za kilka minut.")
        for done in [owner for owner, job in active.items() if not worker.holds(job)]:
            del active[done]
        # Wspólny adres (eduroam, akademik) nie oznacza jednej osoby, więc ta zasada dotyczy tylko kont.
        if login is not None and key in active:
            raise HTTPException(status_code=429, headers={"Retry-After": "30"},
                                detail="Poprzednie pytanie jeszcze czeka w kolejce albo powstaje na nie odpowiedź. "
                                       "Kolejne możesz zadać, gdy się zakończy.")
        wait = limiter.wait(key)
        if wait is not None:
            whose = "na konto" if login is not None else "z tego adresu"
            raise HTTPException(status_code=429, headers={"Retry-After": str(math.ceil(wait))},
                                detail=f"Wyczerpano limit pytań {whose} ({config.rate_limit} w ciągu "
                                       f"{round(config.rate_limit_window_s / 60)} min). Kolejne pytanie można zadać "
                                       f"{minutes(wait)}.")
        turns = [Turn(turn.pytanie, turn.rodzaj, turn.odpowiedz, turn.dzien) for turn in body.historia]
        job = Job(body.pytanie.strip(), body.dzien, body.rocznik, turns, asyncio.get_running_loop())
        job.profile = profile
        job.chosen = body.wybor
        job.state, job.action = body.stan, body.akcja
        if chats is not None:
            # Nowa rozmowa albo cudza (identyfikator innego konta): zakładamy nową.
            job.owner = key
            job.conversation = body.rozmowa if body.rozmowa and chats.owner(body.rozmowa) in (None, key) \
                else new_id()
        worker.submit(job)
        active[key] = job
        return job

    @app.post("/api/pytanie")
    async def ask(body: QuestionIn, request: Request, key: str = Depends(account)) -> dict[str, Any]:
        job = submit(body, key, profile_of(request))
        try:
            while True:
                event, data = await job.events.get()
                if event == "odpowiedz":
                    return data
                if event == "blad":
                    raise HTTPException(status_code=500, detail=data["komunikat"])
        finally:
            app.state.worker.withdraw(job)

    @app.post("/api/pytanie/strumien")
    async def ask_stream(body: QuestionIn, request: Request, key: str = Depends(account)) -> StreamingResponse:
        job = submit(body, key, profile_of(request))

        async def events() -> AsyncIterator[str]:
            try:
                while True:
                    try:
                        event, data = await asyncio.wait_for(job.events.get(), timeout=KEEPALIVE_S)
                    except TimeoutError:
                        yield ": czekam\n\n"
                        continue
                    yield f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
                    if event == "koniec":
                        return
            finally:  # także gdy przeglądarka zamknie połączenie: pytanie znika z kolejki
                app.state.worker.withdraw(job)

        return StreamingResponse(events(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.get("/api/przepis", dependencies=[Depends(account)])
    async def provision(dzielo: str, jednostka: str, dzien: date | None = None) -> list[dict[str, Any]]:
        found = provision_at(app.state.assistant.searcher.catalog, app.state.library, dzielo, jednostka,
                             dzien or date.today())
        if not found:
            raise HTTPException(status_code=404, detail="Ten przepis nie obowiązuje w wybranym dniu.")
        return found

    @app.get("/api/przepis/historia", dependencies=[Depends(account)])
    async def history(dzielo: str, jednostka: str, wiersz: str | None = None) -> list[dict[str, Any]]:
        # `wiersz`: wiersz tabeli zaznaczony w odpowiedzi (np. „Informatyka”) — brzmienia dostają wycinek z nim.
        return provision_history(app.state.assistant.searcher.catalog, app.state.library, dzielo, jednostka,
                                 wiersz[:200] if wiersz else None)

    @app.get("/api/os-czasu", dependencies=[Depends(account)])
    async def timeline_view() -> dict[str, Any]:
        return {**app.state.timeline, "dzis": date.today().isoformat()}

    @app.get("/api/pulpit")
    async def dashboard_view(request: Request, dzien: date | None = None,
                             key: str = Depends(account)) -> dict[str, Any]:
        """Pulpit startowy według roli i kierunku z profilu (podsumowanie semestru, kafelki akcji)."""
        from ..answering.tools import dashboard

        return await asyncio.to_thread(dashboard, profile_of(request), app.state.assistant.programs,
                                       dzien or date.today())

    @app.get("/api/przedmiot")
    async def subject_view(mk: str = Query(pattern=r"^\d{1,9}$"), cykl: str = Query("", pattern=r"^(\d{4}/\d{4})?$"),
                           key: str = Depends(account)) -> dict[str, Any]:
        """Karta przedmiotu po kodzie z KRK (kliknięcie w tabeli planu, prowadzącego albo zagadnień)."""
        found = await asyncio.to_thread(subject_json, app.state.assistant.programs, mk, cykl)
        if found is None:
            raise HTTPException(status_code=404, detail="Nie ma takiego przedmiotu w planach studiów.")
        return found

    @app.get("/api/prowadzacy")
    async def teacher_view(osoba: str = Query(min_length=3, max_length=120), dzien: date | None = None,
                           key: str = Depends(account)) -> dict[str, Any]:
        """Profil prowadzącego: przedmioty w bieżącym semestrze, wszystkie przedmioty, konsultacje z kart."""
        found = await asyncio.to_thread(teacher_json, app.state.assistant.programs, osoba, dzien or date.today())
        if found is None:
            raise HTTPException(status_code=404, detail="Nie ma takiej osoby w kartach przedmiotów.")
        return found

    @app.get("/api/profil", dependencies=[Depends(account)])
    async def profile_view(request: Request) -> dict[str, Any] | None:
        """Profil studiów z USOS (widok „Twoje studia”); null — bez logowania albo bez zgody na zakres `studies`."""
        found = profile_of(request)
        return profile_json(found, getattr(app.state.assistant, "programs", None)) if found else None

    @app.post("/api/profil", dependencies=[Depends(account)])
    async def profile_change(body: ProfileIn, request: Request) -> JSONResponse:
        """Wybór kierunku, poprawka rocznika albo wyłączenie profilu; lista programów z USOS się nie zmienia."""
        found = profile_of(request)
        if found is None:
            raise HTTPException(status_code=404, detail="Brak profilu studiów — zaloguj się z dostępem do danych "
                                                        "o studiach w USOS.")
        changed = found.changed(body.wybrany, body.cykl, body.wlaczony, clear_cycle=body.cykl == "",
                                block=body.blok or None, clear_block=body.blok == "", semester=body.semestr)
        response = JSONResponse(profile_json(changed, getattr(app.state.assistant, "programs", None)))
        response.set_cookie(PROFILE_COOKIE, login.profiles.issue(changed), max_age=login.sessions.max_age,
                            httponly=True, samesite="lax", secure=login._secure(request))
        return response

    @app.get("/api/stan")
    async def status() -> dict[str, Any]:
        return {"kolejka": app.state.worker.waiting, "model": app.state.assistant.llm.settings.llm_model,
                "logowanie": login is not None, "historia": chats is not None,
                "historia_dni": config.history_days}

    def keeper(key: str = Depends(account)) -> tuple[History, str]:
        if chats is None:
            raise HTTPException(status_code=404, detail="Historia rozmów działa tylko po zalogowaniu.")
        return chats, key

    @app.get("/api/rozmowy")
    async def conversations(owned: tuple[History, str] = Depends(keeper)) -> list[dict[str, str]]:
        store, key = owned
        return store.list(key)

    @app.get("/api/rozmowy/{conversation}")
    async def conversation(conversation: str, owned: tuple[History, str] = Depends(keeper)) -> dict[str, Any]:
        store, key = owned
        found = store.get(key, conversation)
        if found is None:
            raise HTTPException(status_code=404, detail="Nie ma takiej rozmowy w Twojej historii.")
        # Rozmowy zapisane przed podglądem na kartach (wycinek tabeli, cytat w kontekście) dostają go z zapisanych
        # bloków i zaznaczeń — wyglądają jak nowe odpowiedzi.
        for turn in found["tury"]:
            for source in (turn.get("odpowiedz") or {}).get("podstawa") or []:
                if "tabela_podglad" not in source:
                    source.update(card_preview(source))
        return found

    @app.delete("/api/rozmowy/{conversation}")
    async def forget(conversation: str, owned: tuple[History, str] = Depends(keeper)) -> dict[str, int]:
        store, key = owned
        if not store.delete(key, conversation):
            raise HTTPException(status_code=404, detail="Nie ma takiej rozmowy w Twojej historii.")
        return {"usunieto": 1}

    @app.delete("/api/rozmowy")
    async def forget_all(owned: tuple[History, str] = Depends(keeper)) -> dict[str, int]:
        store, key = owned
        return {"usunieto": store.clear(key)}

    @app.get("/dokumenty/{document:path}")
    async def document(document: str, request: Request) -> FileResponse:
        if login is not None and login.account(request) is None:  # odnośnik otwarty po wygaśnięciu sesji
            raise HTTPException(status_code=303, headers={"Location": "/"})
        path = app.state.library.pdf(document)
        if path is None:
            raise HTTPException(status_code=404, detail="Nie ma takiego dokumentu.")
        return FileResponse(path, media_type="application/pdf",
                            headers={"Content-Disposition": f"inline; filename=\"{path.name}\""})

    @app.get("/", include_in_schema=False)
    async def index(request: Request) -> HTMLResponse:
        page = "index.html" if login is None or login.account(request) else "logowanie.html"
        return HTMLResponse(pages[page], headers={"Cache-Control": "no-store"})

    if login is not None:
        app.include_router(login.router())
    app.mount("/static", Static(directory=STATIC_DIR), name="static")
    return app
