import re
import threading
import time
from types import SimpleNamespace
from urllib.parse import parse_qsl

import httpx
from fastapi.testclient import TestClient

from prz_asystent.api.app import create_app
from prz_asystent.api.auth import SESSION_COOKIE, PendingLogins, Sessions, Usos, signature
from prz_asystent.config import Settings
from test_api import FakeAssistant, database

USOS = "https://usos.test"
TOKEN_SECRETS = {"": "", "rt": "rt-secret", "at": "at-secret"}


def test_signature_matches_rfc_5849_example():
    params = {"oauth_consumer_key": "dpf43f3p2l4k3l03", "oauth_token": "nnch734d00sl2jdk",
              "oauth_signature_method": "HMAC-SHA1", "oauth_timestamp": "137131202", "oauth_nonce": "chapoH"}
    assert signature("GET", "http://photos.example.net/photos?file=vacation.jpg&size=original", params,
                     "kd94hf93k423kf44", "pfkkdhi9sl3r4s00") == "MdpQcU8iPSUjWoN/UDMsK2sui9I="


def test_session_cookie_holds_only_keyed_hash_and_expires():
    now = [1000.0]
    sessions = Sessions("tajny-klucz", days=1, clock=lambda: now[0])
    account = sessions.account("424242")
    cookie = sessions.issue(account)

    assert "424242" not in cookie and sessions.read(cookie) == account
    assert account != Sessions("inny-klucz", days=1).account("424242")
    assert sessions.read(cookie.replace(account, sessions.account("1"))) is None  # podmienione konto
    assert sessions.read("smieci") is None and sessions.read(None) is None
    now[0] += 86401
    assert sessions.read(cookie) is None


def test_pending_login_needs_the_same_browser_and_works_once():
    now = [0.0]
    pending = PendingLogins(ttl_s=600, limit=2, clock=lambda: now[0])
    nonce = pending.add("rt", "rt-secret")

    assert pending.take("rt", "obcy-znacznik") is None and pending.take("rt", nonce) is None  # zużyty przy próbie
    nonce = pending.add("rt", "rt-secret")
    assert pending.take("rt", nonce) == "rt-secret" and pending.take("rt", nonce) is None
    nonce = pending.add("rt", "rt-secret")
    now[0] = 601
    assert pending.take("rt", nonce) is None
    nonces = {token: pending.add(token, "s") for token in ("a", "b", "c")}
    assert pending.take("a", nonces["a"]) is None and pending.take("c", nonces["c"]) == "s"  # najstarsze wypadło


def fake_usos(calls: list) -> httpx.MockTransport:
    """USOS API, który sprawdza podpis każdego żądania tak jak prawdziwy serwer."""

    def handler(request: httpx.Request) -> httpx.Response:
        params = dict(parse_qsl(request.content.decode()))
        sign = params.pop("oauth_signature")
        assert sign == signature("POST", str(request.url), params, "consumer-secret",
                                 TOKEN_SECRETS[params.get("oauth_token", "")])
        method = request.url.path.removeprefix("/services/")
        calls.append((method, params))
        if method == "oauth/request_token":
            return httpx.Response(200, text="oauth_token=rt&oauth_token_secret=rt-secret&oauth_callback_confirmed=true")
        if method == "oauth/access_token":
            return httpx.Response(200, text="oauth_token=at&oauth_token_secret=at-secret")
        if method == "users/user":
            return httpx.Response(200, json={"id": "424242"})
        return httpx.Response(404)

    return httpx.MockTransport(handler)


def login_app(tmp_path, helper=None, calls=None):
    settings = Settings(_env_file=None, login_required=True, session_secret="test", usos_base_url=USOS,
                        history_db=tmp_path / "historia.sqlite")
    usos = Usos(USOS, "consumer-key", "consumer-secret", transport=fake_usos(calls if calls is not None else []))
    return create_app(helper or FakeAssistant(), database(tmp_path), SimpleNamespace(write=lambda response: None),
                      settings, usos)


def log_in(test_client: TestClient) -> None:
    started = test_client.get("/logowanie", follow_redirects=False)
    assert started.status_code == 303 and started.headers["location"] == f"{USOS}/services/oauth/authorize?oauth_token=rt"
    back = test_client.get("/logowanie/powrot?oauth_token=rt&oauth_verifier=1234", follow_redirects=False)
    assert back.status_code == 303 and back.headers["location"] == "/"


def test_login_with_usos_opens_the_assistant(tmp_path):
    calls: list = []
    with TestClient(login_app(tmp_path, calls=calls)) as test_client:
        assert "Zaloguj się przez USOS" in test_client.get("/").text
        assert test_client.post("/api/pytanie", json={"pytanie": "Czy mogę?"}).status_code == 401
        assert test_client.get("/api/os-czasu").status_code == 401
        assert test_client.get("/dokumenty/rs/2026", follow_redirects=False).headers["location"] == "/"
        assert test_client.get("/api/stan").json()["logowanie"] is True

        log_in(test_client)
        assert "424242" not in test_client.cookies[SESSION_COOKIE]
        app_page = test_client.get("/").text
        assert 'id="pytanie"' in app_page and 'class="prz-logo brand-logo"' in app_page  # logo uczelni w nagłówku
        assert test_client.post("/api/pytanie", json={"pytanie": "Czy mogę?"}).status_code == 200

        test_client.post("/wyloguj", follow_redirects=False)
        assert "Zaloguj się przez USOS" in test_client.get("/").text

    # Ten USOS nie zna progs/student (np. osoba bez zakresu `studies`): logowanie działa bez profilu studiów.
    assert [method for method, _ in calls] == ["oauth/request_token", "oauth/access_token", "users/user",
                                               "users/user", "progs/student"]
    assert calls[0][1]["oauth_callback"] == "http://testserver/logowanie/powrot"
    assert calls[0][1]["scopes"] == "studies"
    assert calls[1][1]["oauth_verifier"] == "1234" and calls[2][1]["fields"] == "id"


def test_pages_link_versioned_assets_and_static_files_revalidate(tmp_path):
    with TestClient(login_app(tmp_path)) as test_client:
        page = test_client.get("/")
        css = test_client.get("/static/app.css")
        versioned = test_client.get(re.search(r'href="(/static/app\.css\?v=[0-9a-f]{10})"', page.text).group(1))
        font = test_client.get("/static/fonts/literata-normal-latin-ext.woff2")
        logo = test_client.get("/static/img/prz-logo.png")

    assert page.headers["cache-control"] == "no-store" and css.headers["cache-control"] == "no-cache"
    # Adres ze skrótem treści i kroje pisma przeglądarka trzyma bez sprawdzania (odświeżenie nie podmienia krojów).
    assert versioned.headers["cache-control"] == font.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert logo.headers["cache-control"] == "no-cache"
    assert '<link rel="preload" href="/static/fonts/literata-normal-latin-ext.woff2" as="font"' in page.text


def test_login_page_has_university_logo_looping_examples_and_timeline(tmp_path):
    with TestClient(login_app(tmp_path)) as test_client:
        page = test_client.get("/")
        logo = test_client.get("/static/img/prz-logo.png")
        script = test_client.get("/static/login.js")
        previews = [test_client.get(path) for path in ("/v3", "/aplikacja/v1")]

    assert 'href="/logowanie"' in page.text and "prz-logo" in page.text and "/static/login.css?v=" in page.text
    assert "/static/login.js?v=" in page.text and script.text.count("question:") == 5
    assert logo.status_code == 200 and logo.headers["content-type"] == "image/png"
    # Oś czasu z bazy przy starcie: w bazie testowej jeden nowy tekst Regulaminu studiów.
    assert "znaczniki osi czasu" not in page.text and page.text.count('class="band-mark"') == 1
    assert ('data-day="2026-10-01" data-kind="uczelnia"' in page.text
            and 'title="1 października 2026 r. Nowy tekst: Regulamin studiów (Uchwała nr 28/2026)"' in page.text)
    assert "nie widzi Twojego hasła" not in page.text
    assert all(preview.status_code == 404 for preview in previews)  # podglądy wersji do wyboru usunięte


def test_failed_logins_return_to_the_login_page_with_reason(tmp_path):
    with TestClient(login_app(tmp_path)) as test_client:
        foreign = test_client.get("/logowanie/powrot?oauth_token=rt&oauth_verifier=1234", follow_redirects=False)
        test_client.get("/logowanie", follow_redirects=False)
        denied = test_client.get("/logowanie/powrot?oauth_token=rt", follow_redirects=False)

    assert foreign.headers["location"] == "/?blad=wygaslo"  # logowanie nie zaczęło się w tej przeglądarce
    assert denied.headers["location"] == "/?blad=odmowa"


def test_one_question_in_queue_per_account(tmp_path):
    gate = threading.Event()
    helper = FakeAssistant()
    answer = helper.ask

    def slow(*args, **kwargs):
        gate.wait(5)
        return answer(*args, **kwargs)

    helper.ask = slow
    app = login_app(tmp_path, helper)
    with TestClient(app) as test_client:
        log_in(test_client)
        first = threading.Thread(target=test_client.post, args=("/api/pytanie",), kwargs={"json": {"pytanie": "Czy mogę?"}})
        first.start()
        while app.state.worker.waiting == 0:
            time.sleep(0.01)
        second = test_client.post("/api/pytanie", json={"pytanie": "A teraz?"})
        gate.set()
        first.join()
        while app.state.worker.waiting:
            time.sleep(0.01)
        third = test_client.post("/api/pytanie", json={"pytanie": "A teraz?"})

    assert second.status_code == 429 and second.json()["detail"].startswith("Poprzednie pytanie jeszcze czeka")
    assert third.status_code == 200


def test_usos_request_is_retried_once_after_connection_error(monkeypatch):
    import asyncio

    from prz_asystent.api import auth

    monkeypatch.setattr(auth, "RETRY_DELAY_S", 0)
    calls, nonces = [], []
    working = fake_usos(calls)

    def flaky(request: httpx.Request) -> httpx.Response:
        nonces.append(dict(parse_qsl(request.content.decode()))["oauth_nonce"])
        if len(nonces) == 1:
            raise httpx.ConnectError("All connection attempts failed", request=request)
        return working.handler(request)

    usos = Usos(USOS, "consumer-key", "consumer-secret", transport=httpx.MockTransport(flaky))
    assert asyncio.run(usos.request_token("http://test/logowanie/powrot")) == ("rt", "rt-secret")
    assert len(nonces) == 2 and nonces[0] != nonces[1]  # ponowienie z nowym podpisem

    down = Usos(USOS, "consumer-key", "consumer-secret",
                transport=httpx.MockTransport(lambda r: (_ for _ in ()).throw(httpx.ConnectError("x", request=r))))
    try:
        asyncio.run(down.request_token("http://test/logowanie/powrot"))
    except httpx.ConnectError:
        pass
    else:
        raise AssertionError("bez połączenia wyjątek po ponowieniu")
