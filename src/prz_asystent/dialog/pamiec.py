"""Szybki pas: pamięć szkieletów (reports/plan-prawdziwe-ai.md, 6.2).

Szkielet to wiadomość po normalizacji, w której wzmianki połączone przez linker **dokładnie** zastąpiono typami
(`kto prowadzi {przedmiot}`, `a na {n}`), razem z rodzajem kontekstu (podmiot rozmowy, ostatnia operacja, pokazana
lista, trwające dopytanie). Trafienie wymaga równości całego szkieletu i rodzaju kontekstu — bez dopasowań
częściowych, więc pamięć nie może być „pewna” tam, gdzie model nie widział takiego zdania. Akty rozmowy (powitanie,
podziękowanie, pytanie o asystenta) nie zależą od kontekstu (rodzaj „*”).

Wpisy (`dialog/szkielety.jsonl`) powstają tylko poza produkcją: `evaluation rozumienie --szkielety` zapisuje szkielety
przypadków, w których Bielik dał oczekiwany wynik (szablon to odpowiedź modelu z polami opartymi na wiadomości).
Produkcja zapisuje nietrafione wiadomości z wynikiem modelu do `data/logs/rozumienie-RRRR-MM.jsonl`;
`evaluation szkielety --z-dziennika` proponuje z nich nowe wpisy do ręcznego przyjęcia.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from .linker import Linker, skeleton
from .przyklady import context_class
from .rozumienie import Zrozumienie
from .state import ConversationState, find_course

PATH = Path(__file__).with_name("szkielety.jsonl")
LOGS = Path("data/logs")
ANY = "*"
PLACEHOLDERS = ("n", "rocznik", "przedmiot", "kierunek", "osoba")


@dataclass(frozen=True)
class Szkielet:
    klasa: str
    szkielet: str
    zrozumienie: dict[str, Any]  # szablon z polami „{n0}”, „{przedmiot0}”…
    zrodlo: str = ""


def names_for(state: ConversationState, linker: Linker) -> dict[str, list[str]]:
    """Nazwy, które szkielet zastępuje typem: przedmioty z pokazanych list, z centrum uwagi i z programu ramy;
    kierunki z magazynu."""
    store = linker.store
    courses: list[str] = []
    for entity in list(state.lists.get("przedmiot", ())) + [state.focus[kind] for kind in ("przedmiot",)
                                                             if kind in state.focus]:
        found = find_course(store, entity.key)
        if found is not None:
            courses.append(found[1].name)
    if not state.frame.empty:
        from ..programs.match import programs_for

        for row in programs_for(state.frame.to_studies(), store)[:2]:
            courses += [course.name for course in row.courses]
    return {"przedmiot": list(dict.fromkeys(courses)), "kierunek": list(getattr(store, "names", []))}


def surnames_of(linker: Linker) -> set[str]:
    return {last for _, last, _ in linker.people()}


def shape(message: str, state: ConversationState, linker: Linker) -> tuple[str, dict[str, list[Any]]]:
    return skeleton(message, names_for(state, linker), surnames_of(linker))


def template(understood: dict[str, Any], values: dict[str, list[Any]]) -> dict[str, Any]:
    """Odpowiedź modelu jako szablon: wartości równe wzmiankom z wiadomości zastąpione polami typów."""
    def replace_value(value: Any) -> Any:
        for kind in PLACEHOLDERS:
            for number, found in enumerate(values.get(kind, [])):
                if (isinstance(value, str) and isinstance(found, str) and value.strip().lower() == found.lower()) or (
                        kind == "n" and isinstance(value, int) and not isinstance(value, bool) and value == found):
                    return "{" + f"{kind}{number}" + "}"
        return value

    tasks = [{key: (replace_value(value) if key not in ("co", "numery", "to_samo", "akt") else value)
              for key, value in task.items()} for task in understood.get("zadania") or []]
    return {"rozumiem": understood.get("rozumiem", ""), "akt": understood["akt"], "zadania": tasks}


def fill(entry: Szkielet, values: dict[str, list[Any]], message: str) -> Zrozumienie | None:
    def value_of(value: Any) -> Any:
        if isinstance(value, str) and value.startswith("{") and value.endswith("}"):
            name = value[1:-1]
            kind, number = name.rstrip("0123456789"), name[len(name.rstrip("0123456789")):]
            found = values.get(kind, [])
            index = int(number or 0)
            return found[index] if index < len(found) else None
        return value

    tasks = [{key: value_of(value) for key, value in task.items()} for task in entry.zrozumienie.get("zadania") or []]
    if any(value is None and key in ("przedmiot", "osoba", "kierunek", "semestr") for task in tasks
           for key, value in task.items()):
        return None
    try:
        return Zrozumienie.model_validate({"rozumiem": message, "akt": entry.zrozumienie["akt"], "zadania": tasks})
    except ValueError:
        return None


class Pamiec:
    """Indeks szkieletów: (rodzaj kontekstu, szkielet) → szablon zrozumienia."""

    def __init__(self, entries: list[Szkielet]) -> None:
        self.index = {(entry.klasa, entry.szkielet): entry for entry in entries}

    def __len__(self) -> int:
        return len(self.index)

    def znajdz(self, message: str, state: ConversationState, linker: Linker) -> Zrozumienie | None:
        text, values = shape(message, state, linker)
        entry = self.index.get((context_class(state), text)) or self.index.get((ANY, text))
        if entry is None:
            return None
        return fill(entry, values, message)


@lru_cache(maxsize=2)
def load(path: Path = PATH) -> Pamiec:
    entries = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                data = json.loads(line)
                entries.append(Szkielet(data["klasa"], data["szkielet"], data["zrozumienie"], data.get("zrodlo", "")))
    return Pamiec(entries)


def log_miss(message: str, state: ConversationState, linker: Linker, understood: Zrozumienie | None,
             logs: Path = LOGS) -> None:
    """Dziennik nietrafionych wiadomości z wynikiem modelu (do `evaluation szkielety --z-dziennika`)."""
    if understood is None:
        return
    try:
        text, values = shape(message, state, linker)
        logs.mkdir(parents=True, exist_ok=True)
        entry = {"dzien": date.today().isoformat(), "klasa": context_class(state), "szkielet": text,
                 "wiadomosc": message[:400], "zrozumienie": template(understood.model_dump(exclude_defaults=True),
                                                                    values)}
        with (logs / f"rozumienie-{date.today():%Y-%m}.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass  # dziennik nie może przerwać odpowiedzi
