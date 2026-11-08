from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from prz_asystent.api.history import History, title_of
from test_auth import log_in, login_app


def test_history_keeps_conversations_per_account_and_forgets_old_ones(tmp_path):
    now = [datetime(2026, 11, 7, 12, tzinfo=UTC)]
    store = History(tmp_path / "h.sqlite", days=90, limit=2, clock=lambda: now[0])
    answer = {"rodzaj": "odpowiedz", "tekst": "Tak [1]."}

    assert store.append("anna", "rozmowa-0000000001", "Czy mogę wziąć dziekankę?", "2026-11-07", answer)
    assert store.append("anna", "rozmowa-0000000001", "A na ile?", "2026-11-07", answer)
    assert not store.append("bartek", "rozmowa-0000000001", "Cudza rozmowa", None, answer)
    assert store.list("bartek") == [] and store.get("bartek", "rozmowa-0000000001") is None
    saved = store.get("anna", "rozmowa-0000000001")
    assert saved["tytul"] == "Czy mogę wziąć dziekankę?" and [t["pytanie"] for t in saved["tury"]] == [
        "Czy mogę wziąć dziekankę?", "A na ile?"]

    for number in (2, 3):  # limit 2 rozmów na konto: najstarsza wypada
        now[0] += timedelta(minutes=1)
        store.append("anna", f"rozmowa-000000000{number}", f"Pytanie {number}", None, answer)
    assert [item["id"] for item in store.list("anna")] == ["rozmowa-0000000003", "rozmowa-0000000002"]

    now[0] += timedelta(days=91)
    assert store.list("anna") == []
    store.append("anna", "rozmowa-0000000004", "Nowe", None, answer)
    assert store.delete("anna", "rozmowa-0000000004") and not store.delete("anna", "rozmowa-0000000004")
    assert title_of("słowo " * 30).endswith("…") and len(title_of("słowo " * 30)) <= 80


def test_history_wal_switch_works_both_ways(tmp_path):
    path = tmp_path / "h.sqlite"
    assert History(path).journal_mode() == "delete"
    store = History(path, wal=True)
    assert store.journal_mode() == "wal"
    store.append("anna", "rozmowa-0000000001", "Pytanie?", None, {"rodzaj": "odpowiedz", "tekst": "Tak."})
    assert History(path).journal_mode() == "delete"  # wyłączenie wraca do zwykłego dziennika, dane zostają
    assert History(path).owner("rozmowa-0000000001") == "anna"


def test_same_question_asked_again_replaces_recent_one_question_conversation(tmp_path):
    now = [datetime(2026, 11, 8, 0, 8, tzinfo=UTC)]
    store = History(tmp_path / "h.sqlite", clock=lambda: now[0])
    question = "Ile kosztuje semestr zaocznej informatyki?"

    assert store.append("anna", "rozmowa-0000000001", question, "2026-11-08", {"tekst": "A"}) == "rozmowa-0000000001"
    now[0] += timedelta(minutes=12)  # np. odświeżenie strony w trakcie odpowiedzi i to samo pytanie jeszcze raz
    assert store.append("anna", "rozmowa-0000000002", f" {question.upper()} ", "2026-11-08",
                        {"tekst": "B"}) == "rozmowa-0000000001"
    assert store.get("anna", "rozmowa-0000000001")["tury"][0]["odpowiedz"] == {"tekst": "B"}
    # Inny dzień stanu prawnego, inne konto, rozmowa z kilkoma pytaniami albo po godzinie: osobne rozmowy.
    assert store.append("anna", "rozmowa-0000000003", question, "2025-01-15", {}) == "rozmowa-0000000003"
    assert store.append("bartek", "rozmowa-0000000004", question, "2026-11-08", {}) == "rozmowa-0000000004"
    store.append("anna", "rozmowa-0000000003", "A dla drugiego stopnia?", "2025-01-15", {})
    assert store.append("anna", "rozmowa-0000000005", question, "2025-01-15", {}) == "rozmowa-0000000005"
    now[0] += timedelta(minutes=61)
    assert store.append("anna", "rozmowa-0000000006", question, "2026-11-08", {}) == "rozmowa-0000000006"
    assert len(store.list("anna")) == 4


def test_answers_are_saved_to_history_and_can_be_deleted(tmp_path):
    app = login_app(tmp_path)
    with TestClient(app) as test_client:
        log_in(test_client)
        first = test_client.post("/api/pytanie", json={"pytanie": "Czy mogę wziąć dziekankę?"}).json()
        conversation = first["rozmowa"]
        second = test_client.post("/api/pytanie", json={"pytanie": "A na ile?", "rozmowa": conversation}).json()
        other = test_client.post("/api/pytanie", json={"pytanie": "Drugie pytanie"}).json()
        listed = test_client.get("/api/rozmowy").json()
        opened = test_client.get(f"/api/rozmowy/{conversation}").json()
        status = test_client.get("/api/stan").json()
        deleted = test_client.delete(f"/api/rozmowy/{conversation}")
        after = test_client.get("/api/rozmowy").json()
        missing = test_client.get(f"/api/rozmowy/{conversation}")

    assert second["rozmowa"] == conversation and other["rozmowa"] != conversation
    assert [item["tytul"] for item in listed] == ["Drugie pytanie", "Czy mogę wziąć dziekankę?"]
    assert [turn["pytanie"] for turn in opened["tury"]] == ["Czy mogę wziąć dziekankę?", "A na ile?"]
    assert opened["tury"][0]["odpowiedz"]["podstawa"][0]["bloki"][0]["typ"] == "tekst"
    assert status["historia"] is True and status["historia_dni"] == 90
    assert deleted.status_code == 200 and [item["id"] for item in after] == [other["rozmowa"]]
    assert missing.status_code == 404


def test_history_needs_a_session(tmp_path):
    with TestClient(login_app(tmp_path)) as test_client:
        assert test_client.get("/api/rozmowy").status_code == 401
        assert test_client.delete("/api/rozmowy").status_code == 401


def test_old_conversations_get_card_previews_when_opened(tmp_path):
    import json
    import sqlite3

    app = login_app(tmp_path)
    with TestClient(app) as test_client:
        log_in(test_client)
        conversation = test_client.post("/api/pytanie", json={"pytanie": "Ile kosztuje informatyka?"}).json()["rozmowa"]
        # Zapis sprzed podglądu na kartach: bez `tabela_podglad` i `cytat_podglad`, z blokami i zaznaczonym wierszem.
        db = sqlite3.connect(tmp_path / "historia.sqlite")
        turns = json.loads(db.execute("SELECT tury FROM rozmowy WHERE id = ?", (conversation,)).fetchone()[0])
        source = turns[0]["odpowiedz"]["podstawa"][0]
        for key in ("tabela_podglad", "cytat_podglad"):
            source.pop(key, None)
        source["bloki"] = [{"typ": "tabela", "kolumny": ["", "studia I stopnia"], "wiersze": [
            {"grupa": "Wydział Elektrotechniki i Informatyki", "zaznaczony": True},
            {"komorki": ["Elektrotechnika", "3750"], "zaznaczony": False},
            {"komorki": ["Informatyka", "3870"], "zaznaczony": True}]}]
        db.execute("UPDATE rozmowy SET tury = ? WHERE id = ?", (json.dumps(turns, ensure_ascii=False), conversation))
        db.commit()
        db.close()
        opened = test_client.get(f"/api/rozmowy/{conversation}").json()

    preview = opened["tury"][0]["odpowiedz"]["podstawa"][0]["tabela_podglad"]
    assert [row.get("grupa") or row["komorki"][0] for row in preview["wiersze"]] == [
        "Wydział Elektrotechniki i Informatyki", "Elektrotechnika", "Informatyka"]
    assert preview["wiersze"][-1]["zaznaczony"] is True
