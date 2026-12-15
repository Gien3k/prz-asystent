"""Bank przykładów rozumienia (reports/plan-prawdziwe-ai.md, 11 — ograniczenie ryzyka „Bielik myli pola schematu”):
do każdej wiadomości dobierane są najbliższe przykłady z części strojeniowej zbioru `eval/rozumienie.yaml` i trafiają
do wiadomości użytkownika przed blokiem kontekstu. Polecenie systemowe zostaje stałe (pamięć kontekstu serwera).

Nowe sformułowanie, które model rozumie źle, to nowy przykład w banku (dane), a nie kod (zasada A8). Bank buduje
`python -I -m prz_asystent.evaluation rozumienie --bank` (z oczekiwanych zrozumień; `rozumiem` z przebiegu modelu,
gdy był zgodny). Część kontrolna nigdy nie trafia do banku.

Podobieństwo: wyrazy wiadomości bez znaków diakrytycznych, skrócone do rdzenia, liczby jako jeden znak; premia za
ten sam rodzaj kontekstu (podmiot rozmowy, ostatnia operacja, pokazana lista, trwające dopytanie).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from .linker import stems
from .state import ConversationState

BANK_PATH = Path(__file__).with_name("przyklady.jsonl")
CHOSEN = 4
MIN_SCORE = 0.2


@dataclass(frozen=True)
class Przyklad:
    klasa: str
    kontekst: str  # skrócony kontekst („Ostatnio: przedmiot …”)
    wiadomosc: str
    wynik: str  # JSON zrozumienia

    @property
    def tekst(self) -> str:
        prefix = f"{self.kontekst} " if self.kontekst else ""
        return f"{prefix}Wiadomość: {self.wiadomosc}\n{self.wynik}"


words = stems


def context_class(state: ConversationState) -> str:
    """Rodzaj kontekstu: podmiot rozmowy, ostatnia operacja, czy jest lista, czy trwa dopytanie."""
    from .rozumienie import LABELS

    # Ostatnia operacja o danych: dygresja prawna („a co to jest wpis warunkowy?”) nie zmienia, o czym jest rozmowa.
    act = state.last_act
    if act is not None and LABELS.get(act.intent, act.intent) == "przepisy" and state.last_frame_act is not None:
        act = state.last_frame_act
    last = LABELS.get(act.intent, act.intent) if act is not None else "-"
    shown = "lista" if state.lists.get("przedmiot") or state.lists.get("osoba") else "-"
    pending = "dopytanie" if state.pending is not None else "-"
    return f"{state.subject.mode}|{last}|{shown}|{pending}"


@lru_cache(maxsize=4)
def bank(path: Path = BANK_PATH) -> tuple[Przyklad, ...]:
    if not path.exists():
        return ()
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            data = json.loads(line)
            entries.append(Przyklad(data["klasa"], data["kontekst"], data["wiadomosc"], data["wynik"]))
    return tuple(entries)


def choose(message: str, state: ConversationState, entries: tuple[Przyklad, ...] | None = None,
           limit: int = CHOSEN) -> list[Przyklad]:
    """Najbliższe przykłady: podobieństwo wyrazów (Jaccard) z premią za ten sam rodzaj kontekstu."""
    entries = bank() if entries is None else entries
    wanted = words(message)
    if not wanted or not entries:
        return []
    own = context_class(state)
    subject, last = own.split("|")[:2]
    scored = []
    for entry in entries:
        other = words(entry.wiadomosc)
        if not other:
            continue
        score = len(wanted & other) / len(wanted | other)
        parts = entry.klasa.split("|")
        score += 0.15 * (parts[0] == subject) + 0.15 * (parts[1] == last) + 0.05 * (entry.klasa == own)
        if score >= MIN_SCORE:
            scored.append((score, entry))
    scored.sort(key=lambda item: -item[0])
    chosen: list[Przyklad] = []
    for _, entry in scored:
        if entry.wiadomosc == message or any(item.wiadomosc == entry.wiadomosc for item in chosen):
            continue
        chosen.append(entry)
        if len(chosen) >= limit:
            break
    return chosen


def render(chosen: list[Przyklad]) -> str:
    if not chosen:
        return ""
    return "Podobne przykłady (kontekst skrócony):\n\n" + "\n\n".join(entry.tekst for entry in chosen) + "\n\n---\n\n"


def short_context(block: str) -> str:
    """Z bloku kontekstu tylko to, co rozstrzyga rozumienie: rozmowa, ostatnia encja, pokazane, dopytanie."""
    keep = ("Rozmowa dotyczy:", "Ostatnio:", "Pokazane:", "Trwa dopytanie:")
    lines = [line for line in block.splitlines() if line.startswith(keep) and "(brak listy)" not in line
             and "własnych studiów." not in line]
    return " ".join(line if len(line) < 260 else line[:257] + "…" for line in lines)


def entry_json(understanding: dict[str, Any]) -> str:
    return json.dumps(understanding, ensure_ascii=False)
