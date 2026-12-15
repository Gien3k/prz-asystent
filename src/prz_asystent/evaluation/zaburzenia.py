"""Generator zaburzeń dla zbioru rozumienia (reports/plan-prawdziwe-ai.md, 9.1): literówki i brak polskich znaków
na wzmiankach przypadków bazowych, ze stałym ziarnem — ten sam plik wejściowy daje zawsze te same przypadki.

Zaburzana jest wzmianka (przedmiot, osoba, kierunek, temat), a nie słowa pytające: model ma przepisać wzmiankę
dosłownie (z literówką), a łączenie z magazynem należy do kodu (`dialog/linker.py`). Oczekiwane zrozumienie dostaje
tę samą zaburzoną wzmiankę, więc porównanie sprawdza, czy po połączeniu wychodzi ta sama encja.
"""

from __future__ import annotations

import copy
import random
from typing import Any

SEED = 2026
MENTION_FIELDS = ("przedmiot", "osoba", "kierunek", "temat")
_PLAIN = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")
_NEIGHBOURS = {"a": "s", "e": "w", "i": "o", "o": "i", "u": "y", "y": "u", "s": "a", "k": "j", "n": "m", "m": "n",
               "r": "t", "t": "r", "l": "k", "z": "x", "c": "x", "d": "s", "p": "o", "w": "e"}


def plain(text: str) -> str:
    """Bez polskich znaków („sztuczną inteligęcję” → „sztuczna inteligecje”)."""
    return text.translate(_PLAIN)


def typo(word: str, rng: random.Random) -> str:
    """Jedna literówka w wyrazie co najmniej pięcioliterowym: zamiana sąsiednich liter, opuszczenie, podwojenie
    albo sąsiedni klawisz — nigdy na pierwszej literze."""
    if len(word) < 5 or not word.isalpha():
        return word
    position = rng.randrange(1, len(word) - 1)
    kind = rng.choice(("zamiana", "opuszczenie", "podwojenie", "klawisz"))
    if kind == "zamiana":
        return word[:position] + word[position + 1] + word[position] + word[position + 2:]
    if kind == "opuszczenie":
        return word[:position] + word[position + 1:]
    if kind == "podwojenie":
        return word[:position] + word[position] + word[position:]
    letter = word[position].lower()
    return word[:position] + _NEIGHBOURS.get(letter, letter) + word[position + 1:]


def perturb_mention(mention: str, rng: random.Random, mode: str) -> str:
    words = mention.split(" ")
    if mode in ("literowka", "oba"):
        candidates = [index for index, word in enumerate(words) if len(word) >= 5 and word.isalpha()]
        if candidates:
            index = rng.choice(candidates)
            words[index] = typo(words[index], rng)
    text = " ".join(words)
    return plain(text) if mode in ("ogonki", "oba") else text


def _mentions(case: dict[str, Any]) -> list[tuple[int, str, str]]:
    found = []
    for number, task in enumerate((case.get("oczekiwane") or {}).get("zadania") or []):
        for name in MENTION_FIELDS:
            value = task.get(name)
            if isinstance(value, str) and value and value.lower() in case["wiadomosc"].lower() and value != "mój":
                found.append((number, name, value))
    return found


def generate(cases: list[dict[str, Any]], count: int = 50, seed: int = SEED) -> list[dict[str, Any]]:
    """`count` przypadków z kategorii „literowki” z przypadków bazowych z wzmiankami (z obu części zbioru — przypadek
    zaburzony należy do części swojego przypadku bazowego)."""
    rng = random.Random(seed)
    bases = [case for case in cases if case.get("kategoria") != "literowki" and _mentions(case)]
    rng.shuffle(bases)
    modes = ("literowka", "ogonki", "oba")
    made: list[dict[str, Any]] = []
    for base in bases:
        if len(made) >= count:
            break
        mode = modes[len(made) % len(modes)]
        new = copy.deepcopy(base)
        message = base["wiadomosc"]
        changed = False
        done: dict[str, str] = {}  # ta sama wzmianka w kilku zadaniach („Paszkiewicz” — konsultacje i zajęcia)
        for number, name, value in _mentions(base):
            if value in done:
                new["oczekiwane"]["zadania"][number][name] = done[value]
                continue
            replaced = perturb_mention(value, rng, mode)
            start = message.lower().find(value.lower())
            if replaced == value or start < 0:
                continue
            message = message[:start] + replaced + message[start + len(value):]
            new["oczekiwane"]["zadania"][number][name] = done[value] = replaced
            changed = True
        if mode in ("ogonki", "oba"):
            message = plain(message)
            for task in new["oczekiwane"].get("zadania") or []:
                for name in (*MENTION_FIELDS, "kto"):
                    if isinstance(task.get(name), str):
                        task[name] = plain(task[name])
        if not changed and message == base["wiadomosc"]:
            continue
        new.update(id=f"L{len(made) + 1:03d}", kategoria="literowki", wiadomosc=message, zrodlo=base["id"],
                   zaburzenie=mode)
        made.append(new)
    return made
