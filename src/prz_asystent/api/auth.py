"""Logowanie kontem USOS Politechniki Rzeszowskiej.

USOS API uczelni (usosapps.prz.edu.pl) udostępnia OAuth 1.0a z kluczem aplikacji wygenerowanym samodzielnie na stronie
dla twórców. Osoba loguje się na stronie CAS uczelni i zatwierdza dostęp, a aplikacja dostaje tylko token. Z USOS
pobieramy wyłącznie identyfikator konta, zamieniamy go na skrót z tajnym kluczem (identyfikatory są krótkimi liczbami,
więc zwykły skrót dałoby się odwrócić) i zapominamy token. W ciasteczku sesji, podpisanym kluczem SESSION_SECRET, jest
tylko ten skrót i czas ważności; skrót jest też kluczem limitu pytań.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import parse_qsl, quote, urlencode, urlsplit

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse

from ..config import Settings
from ..profile import MAX_PROGRAMMES, Profile, from_usos
from .limits import RateLimiter, client_key

log = logging.getLogger(__name__)
RETRIES = 1  # ponowienia zapytania do USOS przy błędzie połączenia
RETRY_DELAY_S = 0.5

SESSION_COOKIE = "sesja"
PROFILE_COOKIE = "profil"  # profil studiów z USOS (podpisany; patrz ProfileCookies)
LOGIN_COOKIE = "logowanie"  # losowy znacznik przeglądarki, która zaczęła logowanie
LOGIN_TTL_S = 600


# Pola profilu. Obiekty zagnieżdżone z podpolami: `faculty` bez nich USOS odrzuca (400 „You must to use a subfield
# selector in your 'stats' field” — domyślne pola wydziału obejmują statystyki), a `programme` z progs/student ma tylko
# to, czego używa profil. `stages` nie przyjmuje podpól. Sprawdzone na usosapps.prz.edu.pl 8.11.2026.
USER_FIELDS = "id|student_status|staff_status|phd_student_status"
STUDENT_FIELDS = "id|programme[id|description]|status|admission_date|stages|is_primary"
PROGRAMME_FIELDS = "id|name|faculty[id|name]|mode_of_studies|level_of_studies|level"


def usos_error(error: httpx.HTTPStatusError) -> str:
    """Opis błędu USOS do dziennika: metoda, kod i komunikat API (bez parametrów żądania i danych osoby)."""
    try:
        message = str(error.response.json().get("message", ""))[:200]
    except ValueError:
        message = ""
    return f"{error.request.url.path} {error.response.status_code}" + (f": {message}" if message else "")


def _encode(value: str) -> str:
    """Kodowanie procentowe OAuth 1.0a (RFC 5849, 3.6): bez zmian zostają tylko litery, cyfry i „-._~”."""
    return quote(value, safe="-._~")


def signature(method: str, url: str, params: dict[str, str], consumer_secret: str, token_secret: str = "") -> str:
    """Podpis HMAC-SHA1 żądania (RFC 5849, 3.4); `params` to parametry żądania razem z oauth_* (bez podpisu).
    Adres bez portu: USOS i testy używają domyślnych portów."""
    parts = urlsplit(url)
    base_url = f"{parts.scheme.lower()}://{parts.netloc.lower()}{parts.path or '/'}"
    pairs = sorted((_encode(name), _encode(value)) for name, value in [*params.items(), *parse_qsl(parts.query)])
    normalized = "&".join(f"{name}={value}" for name, value in pairs)
    base = "&".join((method.upper(), _encode(base_url), _encode(normalized)))
    key = f"{_encode(consumer_secret)}&{_encode(token_secret)}"
    return base64.b64encode(hmac.new(key.encode(), base.encode(), hashlib.sha1).digest()).decode()


class Usos:
    """Klient USOS API: tokeny OAuth 1.0a i identyfikator zalogowanej osoby."""

    def __init__(self, base_url: str, consumer_key: str, consumer_secret: str,
                 transport: httpx.AsyncBaseTransport | None = None, timeout_s: float = 15.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._key, self._secret = consumer_key, consumer_secret
        self._client = httpx.AsyncClient(transport=transport, timeout=timeout_s)

    async def _call(self, method: str, params: dict[str, str], token: str = "", token_secret: str = "") -> httpx.Response:
        url = f"{self.base_url}/services/{method}"
        for attempt in range(RETRIES + 1):
            # Każda próba z nowym podpisem: USOS odrzuca powtórzony nonce.
            signed = {**params, "oauth_consumer_key": self._key, "oauth_nonce": secrets.token_hex(16),
                      "oauth_signature_method": "HMAC-SHA1", "oauth_timestamp": str(int(time.time())),
                      "oauth_version": "1.0"}
            if token:
                signed["oauth_token"] = token
            signed["oauth_signature"] = signature("POST", url, signed, self._secret, token_secret)
            try:
                response = await self._client.post(url, data=signed)
            except httpx.TransportError:
                # Przejściowy brak połączenia z USOS (zdarzał się w logach pojedynczo): jedno ponowienie.
                if attempt == RETRIES:
                    raise
                await asyncio.sleep(RETRY_DELAY_S)
                continue
            response.raise_for_status()
            return response
        raise AssertionError("nieosiągalne")

    async def request_token(self, callback: str, scopes: str = "") -> tuple[str, str]:
        """Token żądania; bez zakresów USOS daje tylko podstawowe dane (identyfikator, imię i nazwisko). Zakres
        `studies` pozwala odczytać programy studiów osoby (profil „Twoje studia”)."""
        params = {"oauth_callback": callback, **({"scopes": scopes} if scopes else {})}
        reply = dict(parse_qsl((await self._call("oauth/request_token", params)).text))
        return reply["oauth_token"], reply["oauth_token_secret"]

    def authorize_url(self, token: str) -> str:
        return f"{self.base_url}/services/oauth/authorize?{urlencode({'oauth_token': token})}"

    async def access_token(self, token: str, token_secret: str, verifier: str) -> tuple[str, str]:
        reply = dict(parse_qsl((await self._call("oauth/access_token", {"oauth_verifier": verifier},
                                                 token, token_secret)).text))
        return reply["oauth_token"], reply["oauth_token_secret"]

    async def user_id(self, token: str, token_secret: str) -> str:
        return str((await self._call("users/user", {"fields": "id"}, token, token_secret)).json()["id"])

    async def profile(self, token: str, token_secret: str) -> Profile:
        """Profil studiów: rola (users/user), aktywne programy (progs/student — wymaga zakresu `studies`) i ich
        kierunek, wydział, poziom i forma (progs/programme). Bez numeru albumu, ocen i danych osobowych."""
        user = (await self._call("users/user", {"fields": USER_FIELDS}, token, token_secret)).json()
        studies = (await self._call("progs/student", {"active_only": "true", "fields": STUDENT_FIELDS},
                                    token, token_secret)).json()
        programmes: dict[str, dict] = {}
        for item in studies[: MAX_PROGRAMMES * 2]:
            programme_id = str((item.get("programme") or {}).get("id") or "")
            if programme_id and programme_id not in programmes:
                try:
                    programmes[programme_id] = (await self._call(
                        "progs/programme", {"programme_id": programme_id, "fields": PROGRAMME_FIELDS},
                        token, token_secret)).json()
                except httpx.HTTPStatusError as error:
                    # Bez szczegółów programu zostaje nazwa z progs/student (kierunek i forma z jej treści).
                    log.warning("Nie udało się pobrać programu studiów z USOS: %s", usos_error(error))
                    programmes[programme_id] = {}
        return from_usos(user, studies, programmes)

    async def close(self) -> None:
        await self._client.aclose()


class Sessions:
    """Ciasteczko sesji „konto.ważność.podpis”; konto to skrót identyfikatora USOS z tajnym kluczem."""

    def __init__(self, secret: str, days: float, clock: Callable[[], float] = time.time) -> None:
        self._secret = secret.encode()
        self.max_age = int(days * 86400)
        self.clock = clock

    def account(self, usos_id: str) -> str:
        return hmac.new(self._secret, f"usos:{usos_id}".encode(), hashlib.sha256).hexdigest()[:24]

    def issue(self, account: str) -> str:
        expires = int(self.clock()) + self.max_age
        return f"{account}.{expires}.{self._sign(f'{account}.{expires}')}"

    def read(self, value: str | None) -> str | None:
        """Konto z ważnego ciasteczka albo None (brak, podrobione, wygasłe)."""
        parts = (value or "").split(".")
        if len(parts) != 3:
            return None
        account, expires, sign = parts
        if not hmac.compare_digest(sign, self._sign(f"{account}.{expires}")):
            return None
        return account if expires.isdigit() and int(expires) > self.clock() else None

    def _sign(self, text: str) -> str:
        return hmac.new(self._secret, f"sesja:{text}".encode(), hashlib.sha256).hexdigest()[:32]


class ProfileCookies:
    """Ciasteczko profilu studiów „dane.podpis”: dane to JSON w base64url, podpis kluczem SESSION_SECRET. Osoba może
    zmienić tylko wybór kierunku, rocznik i włączenie (POST /api/profil), a nie listę programów z USOS."""

    def __init__(self, secret: str) -> None:
        self._secret = secret.encode()

    def issue(self, profile: Profile) -> str:
        data = base64.urlsafe_b64encode(json.dumps(profile.to_dict(), ensure_ascii=False,
                                                   separators=(",", ":")).encode()).decode().rstrip("=")
        return f"{data}.{self._sign(data)}"

    def read(self, value: str | None) -> Profile | None:
        data, _, sign = (value or "").partition(".")
        if not data or not hmac.compare_digest(sign, self._sign(data)):
            return None
        try:
            return Profile.from_dict(json.loads(base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))))
        except (ValueError, TypeError, AttributeError):
            return None

    def _sign(self, text: str) -> str:
        return hmac.new(self._secret, f"profil:{text}".encode(), hashlib.sha256).hexdigest()[:32]


@dataclass
class _Pending:
    secret: str
    nonce: str
    created: float
    studies: bool = True  # logowanie z zakresem `studies` (profil „Twoje studia”)


class PendingLogins:
    """Rozpoczęte logowania: token żądania → jego sekret i znacznik przeglądarki; najwyżej `limit`, przez `ttl_s`."""

    def __init__(self, ttl_s: float = LOGIN_TTL_S, limit: int = 1000,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.ttl_s, self.limit, self.clock = ttl_s, limit, clock
        self._items: OrderedDict[str, _Pending] = OrderedDict()

    def add(self, token: str, secret: str, studies: bool = True) -> str:
        now = self.clock()
        while self._items and (len(self._items) >= self.limit
                               or next(iter(self._items.values())).created <= now - self.ttl_s):
            self._items.popitem(last=False)
        nonce = secrets.token_urlsafe(16)
        self._items[token] = _Pending(secret, nonce, now, studies)
        return nonce

    def take(self, token: str, nonce: str) -> str | None:
        """Sekret tokenu, jeśli logowanie zaczęła ta sama przeglądarka i nie minął czas; token działa raz."""
        found = self.take_pending(token, nonce)
        return found.secret if found else None

    def take_pending(self, token: str, nonce: str) -> _Pending | None:
        found = self._items.pop(token, None)
        if found is None or found.created <= self.clock() - self.ttl_s:
            return None
        return found if nonce and hmac.compare_digest(found.nonce, nonce) else None


class Login:
    """Logowanie przez USOS: endpointy /logowanie, /logowanie/powrot, /wyloguj i odczyt konta z ciasteczka."""

    def __init__(self, settings: Settings, usos: Usos | None = None) -> None:
        key = settings.usos_consumer_key.get_secret_value()
        secret = settings.usos_consumer_secret.get_secret_value()
        if usos is None and not (key and secret):
            raise RuntimeError("Logowanie (LOGIN_REQUIRED=true) wymaga USOS_CONSUMER_KEY i USOS_CONSUMER_SECRET w .env.")
        session_secret = settings.session_secret.get_secret_value()
        if not session_secret:
            log.warning("Brak SESSION_SECRET w .env: sesje wygasną przy ponownym uruchomieniu aplikacji.")
            session_secret = secrets.token_urlsafe(32)
        self.usos = usos or Usos(settings.usos_base_url, key, secret)
        self.sessions = Sessions(session_secret, settings.session_days)
        self.profiles = ProfileCookies(session_secret)
        self.scopes = settings.usos_scopes
        self.pending = PendingLogins()
        self.starts = RateLimiter(20, 600)  # rozpoczęte logowania z jednego adresu: każde to zapytanie do USOS
        self.public_url = settings.public_url
        self.trust_forwarded_for = settings.trust_forwarded_for

    def account(self, request: Request) -> str | None:
        return self.sessions.read(request.cookies.get(SESSION_COOKIE))

    def profile(self, request: Request) -> Profile | None:
        return self.profiles.read(request.cookies.get(PROFILE_COOKIE))

    async def _profile(self, token: str, token_secret: str) -> Profile | None:
        """Profil studiów po zalogowaniu; bez niego (odmowa zakresu, błąd USOS) logowanie działa jak wcześniej."""
        try:
            return await self.usos.profile(token, token_secret)
        except httpx.HTTPStatusError as error:
            log.warning("Nie udało się pobrać profilu studiów z USOS: %s", usos_error(error))
            return None
        except (httpx.HTTPError, KeyError, ValueError, TypeError, AttributeError) as error:
            log.warning("Nie udało się pobrać profilu studiów z USOS: %s", error.__class__.__name__)
            return None

    def _base(self, request: Request) -> str:
        return (self.public_url or str(request.base_url)).rstrip("/")

    def _secure(self, request: Request) -> bool:
        return self._base(request).startswith("https://")

    def router(self) -> APIRouter:
        router = APIRouter(include_in_schema=False)

        @router.get("/logowanie")
        async def start(request: Request, studia: str = "1") -> RedirectResponse:
            if self.account(request):
                return RedirectResponse("/", status_code=303)
            if self.starts.wait(client_key(request, self.trust_forwarded_for)) is not None:
                return _home("limit")
            # Zakres `studies` (profil „Twoje studia”) jest opcjonalny: /logowanie?studia=0 loguje jak wcześniej.
            scopes = self.scopes if studia != "0" else ""
            try:
                token, secret = await self.usos.request_token(f"{self._base(request)}/logowanie/powrot", scopes)
            except httpx.TransportError as error:
                log.warning("USOS nie odpowiada przy starcie logowania: %s", error.__class__.__name__)
                return _home("usos")
            except (httpx.HTTPError, KeyError):
                log.exception("USOS nie wydał tokenu żądania")
                return _home("usos")
            response = RedirectResponse(self.usos.authorize_url(token), status_code=303)
            response.set_cookie(LOGIN_COOKIE, self.pending.add(token, secret, bool(scopes)), max_age=LOGIN_TTL_S,
                                path="/logowanie",
                                httponly=True, samesite="lax", secure=self._secure(request))
            return response

        @router.get("/logowanie/powrot")
        async def back(request: Request, oauth_token: str = "", oauth_verifier: str = "") -> RedirectResponse:
            pending = self.pending.take_pending(oauth_token, request.cookies.get(LOGIN_COOKIE, ""))
            if pending is None:
                return _home("wygaslo")
            if not oauth_verifier:
                return _home("odmowa")
            try:
                token, token_secret = await self.usos.access_token(oauth_token, pending.secret, oauth_verifier)
                usos_id = await self.usos.user_id(token, token_secret)
            except httpx.TransportError as error:
                log.warning("USOS nie odpowiada przy potwierdzeniu logowania: %s", error.__class__.__name__)
                return _home("usos")
            except (httpx.HTTPError, KeyError, ValueError):
                log.exception("USOS nie potwierdził logowania")
                return _home("usos")
            profile = await self._profile(token, token_secret) if pending.studies else None
            response = RedirectResponse("/", status_code=303)
            response.set_cookie(SESSION_COOKIE, self.sessions.issue(self.sessions.account(usos_id)),
                                max_age=self.sessions.max_age, httponly=True, samesite="lax",
                                secure=self._secure(request))
            if profile is not None and profile.programy:
                response.set_cookie(PROFILE_COOKIE, self.profiles.issue(profile), max_age=self.sessions.max_age,
                                    httponly=True, samesite="lax", secure=self._secure(request))
            else:
                response.delete_cookie(PROFILE_COOKIE)
            response.delete_cookie(LOGIN_COOKIE, path="/logowanie")
            return response

        @router.post("/wyloguj")
        async def logout() -> RedirectResponse:
            response = RedirectResponse("/", status_code=303)
            response.delete_cookie(SESSION_COOKIE)
            response.delete_cookie(PROFILE_COOKIE)
            return response

        return router


def _home(error: str) -> RedirectResponse:
    """Powrót na stronę logowania z kodem błędu, który strona zamienia na komunikat."""
    return RedirectResponse(f"/?blad={error}", status_code=303)
