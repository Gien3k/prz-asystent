"""Strażnik zasad architektury rozmowy (reports/plan-naprawy-konwersacji.md, Z1 i Z7), analiza AST:

- potok odpowiedzi, szablony, dopytania i pakiet `dialog` (poza leksykonem i interpreterem) nie czytają surowego
  tekstu: bez `re`, bez `in` / `startswith` / `endswith` / `split` na zmiennych z tekstem wiadomości;
- funkcje dawnego łańcucha reguł kontynuacji (lista z 4.9) nie istnieją;
- liczba wywołań `re.*` w pozostałych modułach warstwy rozumienia (tests/data/straznik.json) może tylko maleć —
  nowe sformułowanie trafia do modelu albo jako dane do `dialog/leksykon.yaml`, a nie jako kolejny wzorzec w kodzie.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "prz_asystent"
LIMITS = ROOT / "tests" / "data" / "straznik.json"

GUARDED = ["answering/assistant.py", "answering/instant.py", "answering/clarify.py"] + sorted(
    f"dialog/{path.name}" for path in (SRC / "dialog").glob("*.py") if path.name not in ("lexicon.py", "interpret.py"))
TEXT_NAMES = {"question", "asked", "utterance", "text"}
TEXT_METHODS = {"startswith", "endswith", "split", "rsplit", "find", "index", "count"}
REMOVED = {
    "answering/studies.py": ["follow_up_semester", "follow_up_exams", "ordinal_reference", "nth_course",
                             "course_question", "follow_up_pronoun_course", "with_semester"],
    "answering/people.py": ["follow_up_teacher"],
    "answering/assistant.py": ["_picked_course", "self_contained", "borrowed_person", "_last_teacher"],
    "answering/clarify.py": ["intent_clarification", "with_choice", "strip_choice"],
    "answering/instant.py": ["candidate", "suggestions"],
    "answering/question.py": ["standalone"],
    "answering/router.py": ["canonical", "faithful", "preserve"],
}
# Pozostałe moduły warstwy rozumienia: rozpoznawanie encji ze słownika danych (kierunki, przedmioty, osoby, okresy).
UNDERSTANDING = ["answering/studies.py", "answering/people.py", "answering/subjects.py", "answering/faculty.py",
                 "answering/fees.py", "answering/tools.py", "answering/question.py", "answering/courses.py",
                 "answering/hints.py", "answering/legaltext.py", "programs/match.py", "dialog/lexicon.py",
                 "dialog/interpret.py"]


def _tree(name: str) -> ast.Module:
    return ast.parse((SRC / name).read_text(encoding="utf-8"))


def _is_text(node: ast.AST) -> bool:
    return (isinstance(node, ast.Name) and node.id in TEXT_NAMES) or (
        isinstance(node, ast.Attribute) and node.attr in TEXT_NAMES)


def violations(name: str) -> list[str]:
    found = []
    for node in ast.walk(_tree(name)):
        if isinstance(node, ast.Import) and any(alias.name == "re" for alias in node.names):
            found.append(f"{name}:{node.lineno} import re")
        if isinstance(node, ast.ImportFrom) and node.module == "re":
            found.append(f"{name}:{node.lineno} from re import")
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "re":
            found.append(f"{name}:{node.lineno} re.{node.attr}")
        if isinstance(node, ast.Compare) and any(isinstance(op, (ast.In, ast.NotIn)) for op in node.ops) and \
                any(_is_text(part) for part in node.comparators):
            found.append(f"{name}:{node.lineno} „in” na tekście wiadomości")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in TEXT_METHODS \
                and _is_text(node.func.value):
            found.append(f"{name}:{node.lineno} {node.func.attr}() na tekście wiadomości")
    return found


def regex_calls(name: str) -> int:
    return sum(1 for node in ast.walk(_tree(name)) if isinstance(node, ast.Call)
               and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name)
               and node.func.value.id == "re")


def test_potok_nie_czyta_tekstu_wiadomosci() -> None:
    found = [problem for name in GUARDED for problem in violations(name)]
    assert not found, "\n".join(found)


def test_dawny_lancuch_regul_usuniety() -> None:
    present = []
    for name, functions in REMOVED.items():
        defined = {node.name for node in ast.walk(_tree(name)) if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
        present += [f"{name}: {function}" for function in functions if function in defined]
    assert not present, present
    # Parametry dawnego routera i przepisywania pytania nie istnieją w `Assistant.ask`.
    ask = next(node for node in ast.walk(_tree("answering/assistant.py"))
               if isinstance(node, ast.FunctionDef) and node.name == "ask")
    assert not {"route", "probe"} & {arg.arg for arg in ask.args.args}


def test_wzorcow_w_warstwie_rozumienia_tylko_ubywa() -> None:
    limits = json.loads(LIMITS.read_text(encoding="utf-8"))
    counts = {name: regex_calls(name) for name in UNDERSTANDING}
    grown = {name: (limits["pliki"].get(name, 0), count) for name, count in counts.items()
             if count > limits["pliki"].get(name, 0)}
    assert not grown, f"nowe wywołania re.* (było, jest): {grown} — dopisz słownictwo do dialog/leksykon.yaml"
    assert sum(counts.values()) <= limits["razem"]


def test_przyciski_niosa_akcje() -> None:
    """Z7: w potoku i szablonach przycisk (`Choice`) zawsze dostaje akcję — trzeci argument albo `action=`."""
    missing = []
    for name in GUARDED + ["answering/clarify.py"]:
        for node in ast.walk(_tree(name)):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Choice":
                if len(node.args) < 3 and not any(keyword.arg == "action" for keyword in node.keywords):
                    missing.append(f"{name}:{node.lineno}")
    assert not missing, missing


if __name__ == "__main__":  # zapis bieżących liczb (po świadomym usunięciu wzorców)
    counts = {name: regex_calls(name) for name in UNDERSTANDING}
    LIMITS.parent.mkdir(parents=True, exist_ok=True)
    LIMITS.write_text(json.dumps({"razem": sum(counts.values()), "pliki": counts}, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(sum(counts.values()), counts)
