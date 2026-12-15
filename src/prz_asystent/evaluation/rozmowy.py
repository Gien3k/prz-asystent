"""Audyt rozmów wieloturowych z Bielikiem (`python -I -m prz_asystent.evaluation rozmowy`): dialogi „prawdziwej
rozmowy” z reports/plan-naprawy-konwersacji.md (D1–D12 i pytania łączone) przez cały potok — prawdziwy interpreter
modelu, wyszukiwanie przepisów i odpowiedź Bielika; stan rozmowy i akcje przycisków jak w aplikacji.

Kontrole tury: kierunek i semestr karty, podmiot rozmowy, koordynator i `C=` odnośnika, osoba, kalkulator, karty
pytania łączonego, brak karty programu przy pytaniu o przepisy, „0 wywołań” (bez modelu na zrozumienie tury i poniżej
0,3 s na serwerze). Raport: reports/audyt-rozmow.md (wymagane 100% dialogów) i udział tur o danych bez modelu.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from .audyt import PROFILE_FDP, buttons, make_profile

DAY = date(2026, 11, 9)
REPORT = Path("reports/audyt-rozmow.md")
RUNS = Path("data/eval_runs")
PROFILE_P = {**PROFILE_FDP, "semestr": 2}
MIBM = "Mechanika i budowa maszyn"
IAD = "Inżynieria i analiza danych"
VARIANT = "WBMiL (Rzeszów), II stopień, stacjonarne"


@dataclass
class Step:
    text: str | None = None
    click: str | None = None
    expect: dict[str, Any] = field(default_factory=dict)


@dataclass
class Dialog:
    ident: str
    title: str
    profile: dict | None
    steps: list[Step]


def dialogs() -> list[Dialog]:
    roommate = [Step("jakie zajęcia ma mój współlokator z mechaniki i budowy maszyn",
                     expect={"kind": "dopytanie", "subject": "other_person"}),
                Step(click=VARIANT, expect={"programme": MIBM, "semester": 1, "fast": True, "text_has": ["współlokator"],
                                            "text_not": ["Twoje studia"]})]
    return [
        # Rozmowa zgłoszona jako test odbioru (reports/plan-prawdziwe-ai.md, 9.3).
        Dialog("Z1", "rozmowa zgłoszona 9.3: powitanie, IOS, pracownia, „w tamtym roku”, prośba łączona", PROFILE_P, [
            Step("cześć", expect={"text_has": ["Inżynieria i analiza danych"], "text_not": ["Proszę bardzo"],
                                  "fast": True}),
            Step("potrzebuje wniosku o IOS", expect={"forms": True, "text_has": [
                "Podanie o indywidualną organizację studiów"], "text_not": ["pdf (pdf)", ".pdf", "_"]}),
            Step("a kto prowadzi pracownię problemową 2?", expect={"coordinator": "dr inż. Andrzej Paszkiewicz"}),
            Step("a w tamtym roku", expect={"kind": "odpowiedz", "no_legal": True,
                                            "text_has": ["Pracownia problemowa II", "2025/2026", "2026/2027"]}),
            Step("a kto prowadzi sztuczną inteligęcję na moim wydziale ale na studiach inżynierskich, dodatkowo daj "
                 "mi wniosek o IOS", expect={"parts": 2, "forms": True, "coordinators_has": "Marcin Kowalik",
                                             "levels": ["pierwszego stopnia"], "text_not": ["Paszkiewicz"]})]),
        Dialog("D1", "zgłoszona rozmowa: współlokator z MiBM, odwołania, powrót do siebie", PROFILE_P, roommate + [
            Step("a jakie zajęcia ma w 2 semestrze?", expect={"programme": MIBM, "semester": 2, "fast": True}),
            Step("a kto prowadzi ten pierwszy?", expect={"subject_card": True, "position": 1}),
            Step("a ten drugi?", expect={"subject_card": True, "position": 2}),
            Step("a u mnie?", expect={"programme": IAD, "semester": 2, "subject": "self",
                                      "starts": "Wracając do Twojego kierunku"}),
            Step("a z czego mam egzaminy?", expect={"programme": IAD, "text_has": ["egzaminem"], "fast": True}),
            Step("ile zapłacę jak nie zdam tych dwóch pierwszych?", expect={"tool": "kalkulator", "selected": 2}),
            Step(click="Wróć do kierunku współlokatora", expect={"programme": MIBM, "semester": 2, "fast": True})]),
        Dialog("D2", "prowadzący między rocznikami (Informatyka kwantowa)", PROFILE_P, [
            Step("kto prowadzi informatykę kwantową?", expect={"coordinator": "dr Ryszard Stagraczyński", "link": "C=2025"}),
            Step("a w roczniku 2026/2027?", expect={"coordinator": "dr inż. Marcin Kowalik", "link": "C=2026"}),
            Step("kiedy ma konsultacje?", expect={"person": "Kowalik"}),
            Step("a u mnie kto to prowadzi?", expect={"coordinator": "dr Ryszard Stagraczyński"})]),
        Dialog("D3", "zmiana zdania i odpowiedź na dopytanie (bez profilu)", None, [
            Step("jakie zajęcia są na 3 semestrze informatyki", expect={"kind": "dopytanie"}),
            Step("pierwszy stopień", expect={"programme": "Informatyka", "semester": 3, "fast": True}),
            Step("nie, jednak zaoczne", expect={"form": "niestacjonarne", "semester": 3}),
            Step("a rok wyżej?", expect={"semester": 5, "form": "niestacjonarne"}),
            Step("a rocznik 2024/2025?", expect={"cycle": "2024/2025", "semester": 5}),
            Step("a egzaminy?", expect={"cycle": "2024/2025", "semester": 5, "text_has": ["egzaminem"]})]),
        Dialog("D4", "skróty myślowe (profil)", PROFILE_P, [
            Step("co mam w tym semestrze", expect={"programme": IAD, "semester": 2}),
            Step("a na 1?", expect={"semester": 1, "fast": True}),
            Step("a egzaminy?", expect={"semester": 1, "text_has": ["egzaminem"], "fast": True}),
            Step("a na 3?", expect={"semester": 3, "text_has": ["egzaminem"], "fast": True}),
            Step("a poprzedni?", expect={"semester": 2, "text_has": ["egzaminem"], "fast": True})]),
        Dialog("D5", "lepkość podmiotu przez dygresję prawną", PROFILE_P, roommate + [
            Step("a co to jest wpis warunkowy?", expect={"no_program": True, "subject": "other_person"}),
            Step("czy on może go dostać po 1 semestrze?", expect={"no_program": True, "subject": "other_person"}),
            Step("czy ja mogę wziąć urlop dziekański?", expect={"no_program": True, "frame": MIBM}),
            Step("dzięki", expect={"frame": MIBM}),
            Step("a jakie ma egzaminy na 2?", expect={"programme": MIBM, "semester": 2, "fast": True})]),
        Dialog("D6", "lista osób i zaimki", PROFILE_P, [
            Step("kto prowadzi Statystykę wielowymiarową i Analizy statystyczne?", expect={"subject_cards": 2}),
            Step("kiedy ten pierwszy ma konsultacje?", expect={"person_of_card": 0}),
            Step("jakie jeszcze przedmioty prowadzi?", expect={"person_of_card": 0}),
            Step("a ten drugi?", expect={"person_of_card": 1})]),
        Dialog("D7", "odwołanie poza listą", PROFILE_P, [
            Step("co mam w tym semestrze", expect={"semester": 2}),
            Step("a ten dwudziesty?", expect={"kind": "dopytanie"})]),
        Dialog("D8", "kierunek podany wprost jest lepki (bez profilu)", None, [
            Step("ile semestrów ma budownictwo I stopnia?", expect={"programme": "Budownictwo"}),
            Step("a jakie są zajęcia na 2?", expect={"programme": "Budownictwo", "semester": 2, "fast": True}),
            Step("a na architekturze?", expect={"programme": "Architektura", "semester": 2})]),
        Dialog("D9", "„w tamtym semestrze”", PROFILE_P, [
            Step("co mam w tym semestrze", expect={"semester": 2}),
            Step("a kto prowadził informatykę kwantową w tamtym semestrze?", expect={"subject_card": True,
                                                                                    "kind": "odpowiedz"})]),
        Dialog("D12", "zasada pokrycia", PROFILE_P, [
            Step("Jakie mam zajęcia w tym semestrze?", expect={"semester": 2, "fast": True}),
            Step("Ile wynosi stypendium rektora w tym semestrze?", expect={"no_program": True})]),
        Dialog("M1", "pytanie łączone: plan + formularz", PROFILE_P, [
            Step("jakie mam zajęcia w tym semestrze i skąd pobrać wniosek o IOS?",
                 expect={"parts": 2, "semester": 2, "forms": True})]),
        Dialog("M2", "pytanie łączone: prowadzący + egzaminy", PROFILE_P, [
            Step("kto prowadzi analizę statystyczną i z czego mam egzaminy?",
                 expect={"parts": 2, "subject_card": True, "text_has": ["egzamin"]})]),
        Dialog("M3", "pytanie łączone: formularz + przepis", PROFILE_P, [
            Step("skąd pobrać formularz o IOS i jakie są warunki stypendium rektora?",
                 expect={"parts": 2, "forms": True, "legal": True})]),
    ]


def verify(expect: dict[str, Any], response: Any, seconds: float, state: dict) -> list[str]:
    problems: list[str] = []
    card = response.program
    subjects = response.subjects.cards if response.subjects else []
    if "kind" in expect and response.kind != expect["kind"]:
        problems.append(f"rodzaj {response.kind}, oczekiwany {expect['kind']}")
    if expect.get("kind") != "dopytanie" and response.kind in ("odmowa", "blad"):
        problems.append(f"rodzaj {response.kind}: {response.text[:100]}")
    for key, value in (("programme", lambda: card.program.name if card else None),
                       ("semester", lambda: card.semester if card else None),
                       ("form", lambda: card.program.form if card else None),
                       ("cycle", lambda: card.program.cycle if card else None)):
        if key in expect and value() != expect[key]:
            problems.append(f"{key}: {value()}, oczekiwane {expect[key]}")
    if "subject" in expect and response.state.subject.mode != expect["subject"]:
        problems.append(f"podmiot {response.state.subject.mode}, oczekiwany {expect['subject']}")
    if "frame" in expect and response.state.frame.programme != expect["frame"]:
        problems.append(f"rama {response.state.frame.programme}, oczekiwana {expect['frame']}")
    for part in expect.get("text_has", []):
        if part not in response.text:
            problems.append(f"tekst bez „{part}”")
    for part in expect.get("text_not", []):
        if part in response.text:
            problems.append(f"tekst z „{part}”")
    if "starts" in expect and not response.text.startswith(expect["starts"]):
        problems.append(f"tekst nie zaczyna się od „{expect['starts']}”")
    if expect.get("fast") and (response.llm_calls or seconds >= 0.3 + 0.0):
        # czas serwera (bez pauzy aplikacji); model nie może być pytany
        if response.llm_calls:
            problems.append(f"wywołania modelu: {response.llm_calls} (oczekiwane 0)")
        if response.seconds.get("razem", seconds) >= 0.3:
            problems.append(f"czas serwera {response.seconds.get('razem', seconds):.2f} s (oczekiwane < 0,3 s)")
    if expect.get("subject_card") and not subjects:
        problems.append("brak karty przedmiotu")
    if "subject_cards" in expect and len(subjects) != expect["subject_cards"]:
        problems.append(f"kart przedmiotów {len(subjects)}, oczekiwane {expect['subject_cards']}")
    if "position" in expect and subjects:
        listed = state.get("listed") or []
        wanted = listed[expect["position"] - 1] if len(listed) >= expect["position"] else None
        if subjects[0].course.name != wanted:
            problems.append(f"przedmiot {subjects[0].course.name}, oczekiwany z pozycji {expect['position']}: {wanted}")
    if "coordinator" in expect:
        found = subjects[0].card.coordinator if subjects and subjects[0].card else None
        if found != expect["coordinator"]:
            problems.append(f"koordynator {found}, oczekiwany {expect['coordinator']}")
    if "link" in expect and not (subjects and subjects[0].card and expect["link"] in subjects[0].card.link):
        problems.append(f"odnośnik bez {expect['link']}")
    if "person" in expect:
        people = [person.full for person in response.teachers.people] if response.teachers else []
        if not any(expect["person"] in person for person in people):
            problems.append(f"osoby {people}, oczekiwana {expect['person']}")
    if "person_of_card" in expect:
        people = [person.full for person in response.teachers.people] if response.teachers else []
        wanted = (state.get("coordinators") or [None, None])[expect["person_of_card"]]
        if people[:1] != [wanted]:
            problems.append(f"osoba {people[:1]}, oczekiwana {wanted}")
    if "tool" in expect and (response.tool or {}).get("rodzaj") != expect["tool"]:
        problems.append(f"narzędzie {(response.tool or {}).get('rodzaj')}, oczekiwane {expect['tool']}")
    if "selected" in expect:
        chosen = [item for item in (response.tool or {}).get("przedmioty", []) if item.get("wybrany")]
        if len(chosen) != expect["selected"]:
            problems.append(f"zaznaczonych przedmiotów {len(chosen)}, oczekiwane {expect['selected']}")
    if expect.get("no_program") and card is not None:
        problems.append("karta programu przy pytaniu o przepisy")
    if "parts" in expect and response.parts != expect["parts"]:
        problems.append(f"części {response.parts}, oczekiwane {expect['parts']}")
    if expect.get("forms") and response.forms is None:
        problems.append("brak karty „Formularze”")
    if expect.get("legal") and not any(step.stage == "wyszukiwanie" for step in response.steps):
        problems.append("część o przepisy bez drogi prawnej")
    if expect.get("no_legal") and any(step.stage == "wyszukiwanie" for step in response.steps):
        problems.append("droga prawna (wyszukiwanie przepisów) zamiast odpowiedzi z danych")
    if "coordinators_has" in expect:
        people = [item.card.coordinator for item in subjects if item.card is not None and item.card.coordinator]
        if not any(expect["coordinators_has"] in person for person in people):
            problems.append(f"koordynatorzy {people}, oczekiwany {expect['coordinators_has']}")
    if "levels" in expect and sorted({item.program.level for item in subjects}) != sorted(expect["levels"]):
        problems.append(f"stopnie kart {sorted({item.program.level for item in subjects})}, oczekiwane {expect['levels']}")
    return problems


def _cards(response: Any) -> list[str]:
    from .audyt import cards

    return cards(response) if response is not None else []


def run(dialog: Dialog, helper: Any) -> list[dict[str, Any]]:
    from ..answering.question import Turn

    profile = make_profile(dialog.profile) if dialog.profile else None
    rows, history, state, previous, memory = [], [], None, None, {}
    for step in dialog.steps:
        action = None
        if step.click:
            found = [button for button in buttons(previous) if step.click.lower() in button.label.lower()]
            if not found:
                rows.append({"tura": f"[przycisk „{step.click}”]", "problemy": [f"brak przycisku „{step.click}”"]})
                return rows
            question, action = found[0].label, found[0].action
        else:
            question = step.text
        start = time.perf_counter()
        try:
            response = helper.ask(question, DAY, history=history[-4:] or None, profile=profile, state=state,
                                  action=action)
        except Exception as error:  # noqa: BLE001 — błąd tury to wynik negatywny
            rows.append({"tura": question, "problemy": [f"wyjątek: {error}"]})
            return rows
        seconds = time.perf_counter() - start
        problems = verify(step.expect, response, seconds, memory)
        if response.program is not None and response.program.semester:
            memory["listed"] = [entity.label for entity in response.state.lists.get("przedmiot", ())]
        if response.subjects is not None and len(response.subjects.cards) > 1:
            memory["coordinators"] = [item.card.coordinator if item.card else None for item in response.subjects.cards]
        rows.append({"tura": question, "rodzaj": response.kind, "droga": response.via, "model": response.llm_calls,
                     "sekundy": round(seconds, 2), "serwer": response.seconds.get("razem"),
                     "dane": response.route_data if hasattr(response, "route_data") else bool(
                         response.program or response.subjects or response.teachers or response.forms or response.tool),
                     "rozumiane": response.asked, "tekst": " ".join(response.text.split())[:240],
                     "tekst_pelny": response.text, "przyciski": [choice.label for choice in buttons(response)],
                     "karty": _cards(response), "problemy": problems})
        history.append(Turn(response.asked or question, response.kind, response.text, DAY))
        state, previous = response.state, response
    return rows


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    from ..answering.assistant import Assistant
    from ..config import Settings

    helper = Assistant(settings=Settings(llm_cache_dir=None))
    results = []
    for dialog in dialogs():
        rows = run(dialog, helper)
        ok = all(not row["problemy"] for row in rows) and len(rows) == len(dialog.steps)
        results.append((dialog, rows, ok))
        print(f"{'OK ' if ok else 'ZLE'} {dialog.ident} {dialog.title}", flush=True)
        for row in rows:
            if row["problemy"]:
                print(f"     {row['tura'][:70]} | {'; '.join(row['problemy'])}", flush=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / f"rozmowy-{date.today().isoformat()}.jsonl").write_text(
        "\n".join(json.dumps({"dialog": dialog.ident, "tury": rows}, ensure_ascii=False) for dialog, rows, _ in results)
        + "\n", encoding="utf-8")
    turns = [row for _, rows, _ in results for row in rows if "droga" in row]
    data_turns = [row for row in turns if row["dane"]]
    without = [row for row in data_turns if not row["model"]]
    passed = sum(ok for _, _, ok in results)
    lines = ["# Audyt rozmów wieloturowych (Bielik, cały potok)", "",
             f"Data: {date.today().isoformat()}. Dialogi z reports/plan-naprawy-konwersacji.md (część 7.2) i pytania "
             "łączone; stan rozmowy i akcje przycisków jak w aplikacji, prawdziwy interpreter modelu.", "",
             f"- dialogi bez problemów: **{passed} z {len(results)}**;",
             f"- tury o dane bez wywołania modelu: {len(without)} z {len(data_turns)}"
             f" ({100 * len(without) // max(1, len(data_turns))}%);",
             f"- średni czas tury: {sum(row['sekundy'] for row in turns) / max(1, len(turns)):.2f} s "
             f"(tury bez modelu: {sum(row['sekundy'] for row in without) / max(1, len(without)):.2f} s).", "",
             "| Dialog | Wynik | Tury | Wywołania modelu |", "|---|---|---|---|"]
    for dialog, rows, ok in results:
        lines.append(f"| {dialog.ident} — {dialog.title} | {'tak' if ok else 'nie'} | {len(rows)} | "
                     f"{sum(row.get('model', 0) or 0 for row in rows)} |")
    for dialog, rows, ok in results:
        lines += ["", f"## {dialog.ident} — {dialog.title}", "", "| Tura | Droga | Model | Czas | Problemy |",
                  "|---|---|---|---|---|"]
        for row in rows:
            lines.append(f"| {row['tura'][:80]} | {row.get('droga', '')} | {row.get('model', '')} | "
                         f"{row.get('sekundy', '')} s | {'; '.join(row['problemy']) or '—'} |")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Dialogi: {passed}/{len(results)}; raport {REPORT}")
    return 0 if passed == len(results) else 1
