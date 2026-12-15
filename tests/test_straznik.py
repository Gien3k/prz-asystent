"""Strażnik zasad architektury rozmowy (reports/plan-prawdziwe-ai.md, 9.2: A7 i A8), analiza AST:

- dawny leksykon, resolver z heurystykami, interpreter delty, nawiązania i szablony natychmiastowe nie istnieją;
- warstwa rozmowy (`dialog/`) i potok odpowiedzi nie czytają tekstu wiadomości: bez `re` i bez `in` / `startswith` /
  `split` na zmiennych z tekstem — poza linkerem encji, językiem odpowiedzi i kontrolą wierności narratora;
- złożoność cyklomatyczna każdej funkcji w `dialog/` do 25 (różnice między operacjami są w rejestrze, a nowe
  sformułowanie to przykład albo wpis pamięci szkieletów, a nie kolejny `if`);
- liczba wywołań `re.*` w warstwie rozumienia spadła z 224 (przed planem) o co najmniej 40% i może tylko maleć
  (tests/data/straznik.json);
- przyciski w potoku zawsze niosą akcję na stanie.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "prz_asystent"
LIMITS = ROOT / "tests" / "data" / "straznik.json"
BEFORE_PLAN = 224  # wywołania re.* w warstwie rozumienia przed planem (commit 75b24bf)
REDUCTION = 0.40

# Wyrażenia regularne w warstwie rozmowy: tylko linker encji, język odpowiedzi i kontrola wierności narratora.
TEXT_READERS = ("linker.py", "jezyk.py", "narrator.py")
GUARDED = ["answering/assistant.py", "answering/prawo.py", "answering/clarify.py"] + sorted(
    f"dialog/{path.name}" for path in (SRC / "dialog").glob("*.py") if path.name not in TEXT_READERS)
TEXT_NAMES = {"question", "asked", "utterance", "text", "message", "wiadomosc"}
TEXT_METHODS = {"startswith", "endswith", "split", "rsplit", "find", "index", "count"}
REMOVED_FILES = ["dialog/lexicon.py", "dialog/leksykon.yaml", "dialog/resolver.py", "dialog/interpret.py",
                 "dialog/intents.py", "dialog/bridge.py", "dialog/memory.py", "answering/instant.py",
                 "answering/router.py"]
REMOVED = {
    "answering/studies.py": ["follow_up_semester", "follow_up_exams", "ordinal_reference", "nth_course",
                             "course_question", "follow_up_pronoun_course", "with_semester", "semester_request",
                             "asks_course_list", "asks_program"],
    "answering/people.py": ["follow_up_teacher", "asks_person_courses", "asked_names", "course_teachers_card"],
    "answering/subjects.py": ["asks_course", "wanted_sections", "ambiguous_courses"],
    "answering/tools.py": ["asks_fail", "asks_content", "asks_compare"],
    "answering/faculty.py": ["forms_card", "topics_card", "asks_topics"],
    "answering/fees.py": ["asks_repeat_fee", "asks_amount"],
    "answering/assistant.py": ["_picked_course", "self_contained", "borrowed_person", "_last_teacher", "_replay",
                               "_model_only_data", "_composite"],
    "answering/clarify.py": ["intent_clarification", "with_choice", "strip_choice"],
    "answering/question.py": ["standalone"],
}
# Warstwa rozumienia: rozpoznawanie encji i odczyt pytania (kierunki, przedmioty, osoby, okresy).
UNDERSTANDING = ["answering/studies.py", "answering/people.py", "answering/subjects.py", "answering/faculty.py",
                 "answering/fees.py", "answering/tools.py", "answering/question.py", "answering/courses.py",
                 "answering/hints.py", "answering/legaltext.py", "answering/odczyt.py", "programs/match.py",
                 "dialog/linker.py", "dialog/jezyk.py", "dialog/narrator.py"]
COMPLEXITY = 25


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


def complexity(function: ast.AST) -> int:
    """Złożoność cyklomatyczna (McCabe): 1 + rozgałęzienia, pętle, wyjątki, warunki w wyrażeniach i składnikach
    logicznych, warunki wyrażeń listowych."""
    count = 1
    for node in ast.walk(function):
        if isinstance(node, (ast.If, ast.For, ast.While, ast.AsyncFor, ast.IfExp, ast.ExceptHandler, ast.match_case)):
            count += 1
        elif isinstance(node, ast.BoolOp):
            count += len(node.values) - 1
        elif isinstance(node, ast.comprehension):
            count += 1 + len(node.ifs)
    return count


def test_dawny_potok_usuniety() -> None:
    present = [name for name in REMOVED_FILES if (SRC / name).exists()]
    assert not present, present
    defined_problems = []
    for name, functions in REMOVED.items():
        defined = {node.name for node in ast.walk(_tree(name)) if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
        defined_problems += [f"{name}: {function}" for function in functions if function in defined]
    assert not defined_problems, defined_problems
    ask = next(node for node in ast.walk(_tree("answering/assistant.py"))
               if isinstance(node, ast.FunctionDef) and node.name == "ask")
    assert not {"route", "probe"} & {arg.arg for arg in ask.args.args}


def test_potok_nie_czyta_tekstu_wiadomosci() -> None:
    found = [problem for name in GUARDED for problem in violations(name)]
    assert not found, "\n".join(found)


def test_zlozonosc_funkcji_w_warstwie_rozmowy() -> None:
    found = []
    for path in sorted((SRC / "dialog").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and complexity(node) > COMPLEXITY:
                found.append(f"dialog/{path.name}: {node.name} ({complexity(node)})")
    assert not found, found


def test_wzorcow_w_warstwie_rozumienia_ubylo_o_40_procent() -> None:
    limits = json.loads(LIMITS.read_text(encoding="utf-8"))
    counts = {name: regex_calls(name) for name in UNDERSTANDING}
    grown = {name: (limits["pliki"].get(name, 0), count) for name, count in counts.items()
             if count > limits["pliki"].get(name, 0)}
    assert not grown, f"nowe wywołania re.* (było, jest): {grown} — nowe sformułowanie to dane (przykład, szkielet)"
    assert sum(counts.values()) <= limits["razem"] <= int(BEFORE_PLAN * (1 - REDUCTION))


def test_przyciski_niosa_akcje() -> None:
    """Z7: w potoku i szablonach przycisk (`Choice`) zawsze dostaje akcję — trzeci argument albo `action=`."""
    missing = []
    for name in GUARDED:
        for node in ast.walk(_tree(name)):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "Choice":
                if len(node.args) < 3 and not any(keyword.arg == "action" for keyword in node.keywords):
                    missing.append(f"{name}:{node.lineno}")
    assert not missing, missing


if __name__ == "__main__":  # zapis bieżących liczb (po świadomym usunięciu wzorców)
    counts = {name: regex_calls(name) for name in UNDERSTANDING}
    LIMITS.parent.mkdir(parents=True, exist_ok=True)
    LIMITS.write_text(json.dumps({"przed_planem": BEFORE_PLAN, "razem": sum(counts.values()), "pliki": counts},
                                 ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(sum(counts.values()), counts)
