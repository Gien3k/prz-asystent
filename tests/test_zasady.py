"""Testy zasad (reports/plan-prawdziwe-ai.md, 9.2 i 9.3) bez modelu: zrozumienie wiadomości podstawione z oczekiwanych
wartości zbioru `eval/rozumienie.yaml` (pytest nie woła modelu), reszta potoku prawdziwa — ugruntowanie, operacje
na magazynie studiów, redakcja i pamięć rozmowy.

- rozmowa zgłoszona jako test odbioru (9.3);
- A3: po rozmowie z osobą i przedmiotem w pamięci 200 wiadomości z wymyśloną nazwą — bez karty i bez encji z pamięci;
- A4: każda prośba łączona — każdy wynik ma swój fragment tekstu albo kartę;
- A5: w rozmowie o danych wiadomości z kategorii czasu, odwołań i aktów nie kończą się odmową regulaminową;
- oczekiwania planu po ugruntowaniu (pole `plan` zbioru);
- A7: orkiestrator bez porównań z nazwami operacji.
"""

from __future__ import annotations

import ast
import random
import sys
from functools import lru_cache
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from test_scenariuszy_studia import DATA, assistant, environment  # noqa: E402

from prz_asystent.answering.prawo import NO_BASIS  # noqa: E402
from prz_asystent.dialog import redakcja  # noqa: E402
from prz_asystent.dialog.linker import Brak, Linker, Pewne  # noqa: E402
from prz_asystent.dialog.operacje import REJESTR, Zasoby  # noqa: E402
from prz_asystent.dialog.rozumienie import Zrozumienie  # noqa: E402
from prz_asystent.dialog.state import find_course  # noqa: E402
from prz_asystent.dialog.tura import obsluz  # noqa: E402
from prz_asystent.evaluation import rozumienie as zbior  # noqa: E402
from prz_asystent.evaluation.audyt import PROFILE_FDP, make_profile  # noqa: E402

needs_data = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite")
DAY = zbior.DAY
IAD = {**PROFILE_FDP, "semestr": 2}


class Understood:
    """Model: zrozumienie podane z góry dla każdej wiadomości (reszta wywołań — atrapa z test_scenariuszy_studia)."""

    def __init__(self, base, answers: dict[str, dict]) -> None:
        self.base, self.answers = base, answers

    def structured(self, messages, schema, **kwargs):
        if schema.__name__ == "Zrozumienie":
            message = messages[-1]["content"].rsplit("Wiadomość: ", 1)[-1]
            return Zrozumienie.model_validate({"rozumiem": message, **self.answers[message]})
        return self.base.structured(messages, schema, **kwargs)


def _helper(answers: dict[str, dict]):
    helper = assistant()
    helper.llm = Understood(helper.llm, answers)
    return helper


@lru_cache(maxsize=1)
def _dataset():
    return zbior.load(ROOT / "eval" / "rozumienie.yaml")


def _turn(case, helper):
    """Tura przypadku zbioru na stanie z jego kontekstu: (tura, odpowiedź redakcji)."""
    helper.llm.answers = {case.message: case.expected}  # ta sama wiadomość bywa w kilku kontekstach
    ctx = zbior.build_context(_dataset(), case.context, helper.programs)
    zasoby = Zasoby(helper, DAY, ctx.profile, ctx.mine, None, None, ctx.state, None, case.message)
    turn = obsluz(ctx.state, case.message, None, zasoby, Linker(helper.programs), helper.llm)
    text = redakcja.compose(turn.wyniki, redakcja.Kontekst(ctx.state, ctx.state.turn, ctx.profile_frame,
                                                           helper.programs))
    return turn, text


# --- 9.3: rozmowa zgłoszona jako test odbioru

REPORTED = [
    ("cześć", {"akt": "powitanie"}),
    ("potrzebuje wniosku o IOS", {"akt": "prosba", "zadania": [{"co": "formularz", "temat": "IOS"}]}),
    ("a kto prowadzi pracownię problemową 2?",
     {"akt": "prosba", "zadania": [{"co": "kto_prowadzi", "przedmiot": "pracownię problemową 2"}]}),
    ("a w tamtym roku", {"akt": "prosba", "zadania": [{"co": "kto_prowadzi", "to_samo": True, "rok": -1}]}),
    ("a kto prowadzi sztuczną inteligęcję na moim wydziale ale na studiach inżynierskich, dodatkowo daj mi wniosek "
     "o IOS", {"akt": "prosba", "zadania": [
         {"co": "kto_prowadzi", "przedmiot": "sztuczną inteligęcję", "wydzial": "mój", "stopien": "I"},
         {"co": "formularz", "temat": "IOS"}]}),
]


@needs_data
def test_rozmowa_zgloszona() -> None:
    helper = _helper(dict(REPORTED))
    profile = make_profile(IAD)
    state, responses = None, []
    for message, _ in REPORTED:
        response = helper.ask(message, DAY, profile=profile, state=state)
        responses.append(response)
        state = response.state
    greeting, form, who, earlier, joint = responses
    assert "Inżynieria i analiza danych" in greeting.text and "Proszę bardzo" not in greeting.text
    assert form.forms is not None and "ios" in form.forms.matters
    card = who.subjects.cards[0]
    assert card.course.name == "Pracownia problemowa II" and card.card.coordinator == "dr inż. Andrzej Paszkiewicz"
    assert not any(step.stage == "wyszukiwanie" for step in earlier.steps) and earlier.kind == "odpowiedz"
    assert "Pracownia problemowa II" in earlier.text and "2025/2026" in earlier.text and "2026/2027" in earlier.text
    assert joint.parts == 2 and joint.forms is not None and "ios" in joint.forms.matters
    people = [item.card.coordinator for item in joint.subjects.cards if item.card is not None]
    assert any("Marcin Kowalik" in person for person in people)
    assert {item.program.level for item in joint.subjects.cards} == {"pierwszego stopnia"}
    shown = joint.text + " ".join(people) + " ".join(" ".join(item.card.teachers) for item in joint.subjects.cards
                                                    if item.card is not None)
    assert "Paszkiewicz" not in shown


# --- A3: zero cichego podstawiania

def _invented(rng: random.Random) -> str:
    syllables = ["zor", "bel", "kwi", "trum", "fen", "gal", "dro", "mix", "pul", "sko", "wyr", "tak", "zyb", "lom"]
    return "".join(rng.choice(syllables) for _ in range(3))


@needs_data
def test_a3_wymyslona_nazwa_bez_podstawiania() -> None:
    linker = Linker(environment().store)
    rng = random.Random(2026)
    answers, messages = {}, []
    templates = [("kto prowadzi {}?", "kto_prowadzi", "przedmiot", "{} stosowaną"),
                 ("jak zaliczyć {}", "przedmiot", "przedmiot", "teorię {}"),
                 ("kiedy konsultacje ma dr {}?", "konsultacje", "osoba", "dr {}owski"),
                 ("co prowadzi prof. {}?", "zajecia_osoby", "osoba", "prof. {}ak")]
    while len(messages) < 200:
        text, op, kind, shape = templates[len(messages) % len(templates)]
        mention = shape.format(_invented(rng).capitalize())
        found = linker.przedmioty(mention) if kind == "przedmiot" else linker.osoby(mention)
        if not isinstance(found, Brak):
            continue  # przypadkiem prawdziwa nazwa
        message = text.format(mention.split(" ", 1)[-1] if kind == "osoba" else mention)
        task = {"co": op, kind: mention}
        if op == "przedmiot":
            task["aspekt"] = "zaliczenie"
        answers[message] = {"akt": "prosba", "zadania": [task]}
        messages.append(message)
    helper = _helper(answers)
    case = next(case for case in _dataset().cases if case.context == "iad-pracownia")
    for message in messages:
        turn, text = _turn(zbior.Case("A3", "S", "nieznane", case.context, message, answers[message]), helper)
        result = turn.wyniki[0]
        assert result.status in ("brak", "dopytanie"), (message, result.status)
        assert result.karty.puste, message
        assert "Pracownia problemowa II" not in text and "Paszkiewicz" not in text, (message, text)


# --- A4, A5 i plan po ugruntowaniu na przypadkach zbioru

def _cases(*categories: str):
    return [case for case in _dataset().cases if case.category in categories and case.expected.get("akt") == "prosba"]


@needs_data
def test_a4_kazda_prosba_laczona_ma_odpowiedz() -> None:
    cases = [case for case in _cases("laczone") if len(case.expected["zadania"]) > 1]
    helper = _helper({case.message: case.expected for case in cases})
    for case in cases:
        turn, text = _turn(case, helper)
        assert len(turn.wyniki) == len(case.expected["zadania"]), case.id
        for result in turn.wyniki:
            assert not result.karty.puste or result.tekst or result.status in ("brak", "dopytanie"), (case.id, result.co)
        parts = [part for part in text.split("\n\n") if part.strip()]
        assert len(parts) >= len(turn.wyniki), (case.id, text)


@needs_data
def test_a5_bez_odmowy_regulaminowej_w_rozmowie_o_danych() -> None:
    cases = [case for case in _dataset().cases if case.category in ("czas", "odwolania", "akty")
             and not any(task["co"] == "przepisy" for task in case.expected.get("zadania") or [])]
    helper = _helper({case.message: case.expected for case in cases})
    for case in cases:
        helper.llm.answers = {case.message: case.expected}
        ctx = zbior.build_context(_dataset(), case.context, helper.programs)
        response = helper.ask(case.message, DAY, profile=ctx.profile, state=ctx.state)
        assert response.kind != "odmowa" and NO_BASIS not in response.text, (case.id, response.text[:120])


def _names(z, kind: str, store) -> object:
    if z.odwolanie:
        keys = [entity.key for entity in z.odwolanie if entity.kind == kind]
        if kind == "przedmiot":
            return sorted({found[1].name for key in keys if (found := find_course(store, key)) is not None})
        return sorted(keys)
    matched = z.przedmioty if kind == "przedmiot" else z.osoby
    if isinstance(matched, Brak):
        return "brak"
    if isinstance(matched, Pewne):
        return sorted(set(matched.nazwy))
    return sorted(set(matched.nazwy)) if matched is not None else None


@needs_data
def test_plan_po_ugruntowaniu() -> None:
    cases = [case for case in _dataset().cases if case.plan]
    helper = _helper({case.message: case.expected for case in cases})
    store = helper.programs
    for case in cases:
        turn, _ = _turn(case, helper)
        assert len(turn.zadania) >= len(case.plan), case.id
        for z, wanted in zip(turn.zadania, case.plan):
            assert z.co == wanted["co"], case.id
            if "przedmioty" in wanted:
                assert _names(z, "przedmiot", store) == (wanted["przedmioty"] if wanted["przedmioty"] == "brak"
                                                          else sorted(wanted["przedmioty"])), case.id
            if "osoby" in wanted:
                assert _names(z, "osoba", store) == (wanted["osoby"] if wanted["osoby"] == "brak"
                                                      else sorted(wanted["osoby"])), case.id
            if "sprawy" in wanted:
                assert [hit.klucz for hit in z.sprawy.trafienia] == wanted["sprawy"], case.id
            if "semestr" in wanted:
                assert z.rama.semester == wanted["semestr"], case.id
            if "rok" in wanted:
                assert z.rok == wanted["rok"], case.id
            if "kierunek" in wanted:
                assert z.rama.programme == wanted["kierunek"], case.id
            if "wydzial" in wanted:
                assert z.zakres is not None and z.zakres.wydzial == wanted["wydzial"], case.id
            if "stopien" in wanted:
                assert z.zakres is not None and z.zakres.stopien == zbior.LEVELS[wanted["stopien"]], case.id


# --- A7: orkiestrator bez gałęzi na nazwach operacji

def test_a7_tura_bez_porownan_z_nazwami_operacji() -> None:
    tree = ast.parse((ROOT / "src" / "prz_asystent" / "dialog" / "tura.py").read_text(encoding="utf-8"))
    names = set(REJESTR)
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for part in [node.left, *node.comparators]:
                values = [part] if isinstance(part, ast.Constant) else (
                    list(part.elts) if isinstance(part, (ast.Tuple, ast.List, ast.Set)) else [])
                if any(isinstance(item, ast.Constant) and item.value in names for item in values):
                    found.append(node.lineno)
        if isinstance(node, ast.Dict) and any(isinstance(key, ast.Constant) and key.value in names
                                              for key in node.keys):
            found.append(node.lineno)
    assert not found, f"dialog/tura.py: porównania z nazwami operacji w wierszach {found}"
