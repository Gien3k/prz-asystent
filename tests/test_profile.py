"""Profil studiów z USOS API (zakres `studies`): odpowiedzi USOS zapisane w tests/data/usos_profil.json (kształt według
publicznej dokumentacji USOS API PRz), bez sieci."""

import json
import re
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qsl

import httpx
from fastapi.testclient import TestClient

from prz_asystent.api.app import create_app
from prz_asystent.api.auth import PROFILE_COOKIE, ProfileCookies, Usos, signature
from prz_asystent.config import Settings
from prz_asystent.profile import Profile, Programme, cycle_of, from_usos, kierunek, role_of, start_of
from test_api import FakeAssistant, database
from test_auth import TOKEN_SECRETS, USOS

RECORDED = json.loads((Path(__file__).parent / "data" / "usos_profil.json").read_text(encoding="utf-8"))


def test_profile_from_recorded_usos_responses():
    profile = from_usos(RECORDED["users/user"], RECORDED["progs/student"], RECORDED["progs/programme"])
    assert profile.rola == "student"
    # Kierunek przerwany (cancelled) odpada; główny program (is_primary) jest wybrany.
    assert [programme.kierunek for programme in profile.programy] == ["Informatyka", "Matematyka"]
    informatics, mathematics = profile.programy
    assert informatics == Programme("Informatyka", "Wydział Elektrotechniki i Informatyki", "pierwszego stopnia",
                                    "stacjonarne", "2024/2025", 5, kod="E-INF-S1",  # id programu z USOS
                                    start="Z")  # przyjęcie we wrześniu — studia od października
    assert mathematics.forma == "niestacjonarne" and mathematics.cykl == "2024/2025"  # przyjęcie w lutym 2025
    assert mathematics.start == "L"  # studia od semestru letniego
    assert profile.wybrany == 1 and profile.cycle == "2024/2025"
    assert profile.group == "studenci"
    studies = profile.changed(chosen=0).studies()
    assert (studies.name, studies.level, studies.form, studies.cycle, studies.semester) == (
        "Informatyka", "pierwszego stopnia", "stacjonarne", "2024/2025", 5)


def test_cycle_role_and_name_rules():
    assert cycle_of("2024-09-20") == "2024/2025" and cycle_of("2025-02-15") == "2024/2025"
    assert cycle_of("2025-07-01") == "2025/2026" and cycle_of(None) is None and cycle_of("bzdura") is None
    assert start_of("2026-02-20") == "L" and start_of("2025-09-25") == "Z" and start_of(None) is None
    assert role_of({"phd_student_status": 2, "student_status": 2}) == "doktorant"
    assert role_of({"student_status": 1, "staff_status": 2}) == "pracownik"
    assert role_of({"student_status": 0, "staff_status": 0}) is None
    assert kierunek("informatyka – stacjonarne I stopnia (inż.)") == "Informatyka"
    assert kierunek("Inżynieria i analiza danych, studia pierwszego stopnia") == "Inżynieria i analiza danych"


def test_profile_changes_and_disabling():
    profile = from_usos(RECORDED["users/user"], RECORDED["progs/student"], RECORDED["progs/programme"])
    corrected = profile.changed(cycle="2023/2024")
    assert corrected.cycle == "2023/2024" and corrected.cycle_override == "2023/2024"
    assert corrected.changed(chosen=0).cycle == "2024/2025"  # poprawka rocznika dotyczyła poprzedniego kierunku
    assert corrected.changed(clear_cycle=True).cycle == "2024/2025"
    assert corrected.changed(cycle="2024/25").cycle == "2023/2024"  # zły zapis rocznika — bez zmiany
    off = profile.changed(enabled=False)
    assert off.studies() is None and off.group is None
    assert "Informatyka" in profile.changed(chosen=0).describe() and "cykl kształcenia 2024/2025" in profile.describe()


def test_profile_cookie_is_signed_and_has_no_personal_data():
    cookies = ProfileCookies("tajny-klucz")
    profile = from_usos(RECORDED["users/user"], RECORDED["progs/student"], RECORDED["progs/programme"])
    value = cookies.issue(profile)
    assert cookies.read(value) == profile
    assert "424242" not in value and "9001" not in value  # bez identyfikatora konta i programu studenta
    data, sign = value.split(".")
    assert cookies.read(f"{data[:-2]}xx.{sign}") is None and ProfileCookies("inny").read(value) is None
    assert cookies.read(None) is None and cookies.read("smieci") is None


def recorded_usos(calls: list, failing: tuple[str, ...] = ()) -> httpx.MockTransport:
    """USOS API z zapisanymi odpowiedziami (podpis każdego żądania sprawdzany jak na prawdziwym serwerze)."""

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
            return httpx.Response(200, json={"id": "424242"} if params["fields"] == "id" else RECORDED["users/user"])
        if method == "progs/student":
            return httpx.Response(200, json=RECORDED["progs/student"])
        if method == "progs/programme":
            # Jak usosapps.prz.edu.pl (8.11.2026): wydział bez podpól to błąd 400, nie dane.
            if re.search(r"(?:^|\|)faculty(?:\||$)", params["fields"]):
                return httpx.Response(400, json={"message": "Parameter 'fields' has invalid value: You must to use a "
                                                            "subfield selector in your 'stats' field."})
            if params["programme_id"] in failing:
                return httpx.Response(500, json={"message": "Internal error"})
            return httpx.Response(200, json=RECORDED["progs/programme"][params["programme_id"]])
        return httpx.Response(404)

    return httpx.MockTransport(handler)


class ProfileAssistant(FakeAssistant):
    """Jak FakeAssistant, a do tego zapamiętuje profil przekazany przez aplikację."""

    def __init__(self) -> None:
        super().__init__()
        self.profiles: list = []

    def ask(self, question, day=None, cohort=None, history=None, progress=None, profile=None):
        self.profiles.append(profile)
        return super().ask(question, day, cohort, history, progress)


def app_with_usos(tmp_path, helper, calls, scopes="studies"):
    settings = Settings(_env_file=None, login_required=True, session_secret="test", usos_base_url=USOS,
                        history_db=tmp_path / "historia.sqlite", usos_scopes=scopes)
    usos = Usos(USOS, "consumer-key", "consumer-secret", transport=recorded_usos(calls))
    return create_app(helper, database(tmp_path), SimpleNamespace(write=lambda response: None), settings, usos)


def test_login_with_studies_scope_stores_profile_and_passes_it_to_the_assistant(tmp_path):
    calls: list = []
    helper = ProfileAssistant()
    with TestClient(app_with_usos(tmp_path, helper, calls)) as test_client:
        assert test_client.get("/api/profil").status_code == 401  # bez sesji
        test_client.get("/logowanie", follow_redirects=False)
        test_client.get("/logowanie/powrot?oauth_token=rt&oauth_verifier=1234", follow_redirects=False)
        assert PROFILE_COOKIE in test_client.cookies

        shown = test_client.get("/api/profil").json()
        assert shown["rola"] == "student" and shown["rocznik"] == "2024/2025" and shown["wybrany"] == 1
        assert [programme["kierunek"] for programme in shown["programy"]] == ["Informatyka", "Matematyka"]

        changed = test_client.post("/api/profil", json={"wybrany": 0, "cykl": "2023/2024"}).json()
        assert changed["wybrany"] == 0 and changed["rocznik"] == "2023/2024"
        assert test_client.post("/api/profil", json={"cykl": "2023"}).status_code == 422
        test_client.post("/api/pytanie", json={"pytanie": "Ile zapłacę za warunek?"})
        profile = helper.profiles[-1]
        assert isinstance(profile, Profile) and profile.programme.kierunek == "Informatyka"
        assert profile.cycle == "2023/2024"

        test_client.post("/wyloguj", follow_redirects=False)
        assert PROFILE_COOKIE not in test_client.cookies
    methods = [method for method, _ in calls]
    assert methods[:5] == ["oauth/request_token", "oauth/access_token", "users/user", "users/user", "progs/student"]
    assert methods.count("progs/programme") == 3 and calls[0][1]["scopes"] == "studies"
    assert all("student_number" not in params.get("fields", "") for _, params in calls)  # bez numeru albumu


def test_profile_survives_a_failing_programme_lookup():
    """Błąd progs/programme dla jednego kierunku: profil zostaje, kierunek i forma z opisu w progs/student."""
    import asyncio

    calls: list = []
    usos = Usos(USOS, "consumer-key", "consumer-secret", transport=recorded_usos(calls, failing=("F-MAT-N1",)))
    profile = asyncio.run(usos.profile("at", "at-secret"))
    assert [programme.kierunek for programme in profile.programy] == ["Informatyka", "Matematyka"]
    assert profile.programy[0].wydzial == "Wydział Elektrotechniki i Informatyki"
    assert profile.programy[1].wydzial is None and profile.programy[1].cykl
    fields = {method: params["fields"] for method, params in calls}
    assert "faculty[id|name]" in fields["progs/programme"] and "programme[id|description]" in fields["progs/student"]


def test_login_without_studies_scope_works_as_before(tmp_path):
    calls: list = []
    helper = ProfileAssistant()
    with TestClient(app_with_usos(tmp_path, helper, calls)) as test_client:
        test_client.get("/logowanie?studia=0", follow_redirects=False)
        test_client.get("/logowanie/powrot?oauth_token=rt&oauth_verifier=1234", follow_redirects=False)
        assert PROFILE_COOKIE not in test_client.cookies
        assert test_client.get("/api/profil").json() is None
        assert test_client.post("/api/profil", json={"wybrany": 0}).status_code == 404
        test_client.post("/api/pytanie", json={"pytanie": "Czy mogę?"})
    assert helper.profiles == [None]  # asystent bez profilu, jak przed zakresem `studies`
    assert [method for method, _ in calls] == ["oauth/request_token", "oauth/access_token", "users/user"]
    assert "scopes" not in calls[0][1]
