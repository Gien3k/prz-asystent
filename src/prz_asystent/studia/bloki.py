"""Rodzaje bloków planu w KRK: plan wspólny, specjalność, grupa przedmiotów do wyboru albo blok pominięty.

KRK wymienia na stronie kierunku wszystkie bloki („Bloki tematyczne (specjalności)”) na jednym poziomie, a wśród nich
są też podtabele planu: grupy przedmiotów do wyboru („Podgrupa modułów wybieralnych”, „Zajęcia wybieralne 5.1”,
„Język obcy”), części planu („Moduły kierunkowe obowiązkowe”, „Przedmioty wspólne”) i bloki robocze („Nowa grupa
raportowa”, „Propozycje zmian”). Rodzaj ustalamy z nazwy i z tego, jaką część programu (ECTS) blok obejmuje:

- pełne plany (co najmniej 85% ECTS największego bloku) o nazwie innej niż grupa wyboru i część wspólna — to
  specjalności; gdy jest tylko jeden taki plan (albo kilka o tej samej nazwie), kierunek nie ma specjalności, a ten
  plan jest planem wspólnym;
- bez pełnych planów (np. Bezpieczeństwo wewnętrzne: „Przedmioty wspólne” 145 ECTS i specjalności po 35 ECTS) —
  największa część wspólna (albo największy blok) to plan wspólny, a pozostałe bloki o zwykłych nazwach to dodatki
  specjalnościowe do wyboru;
- grupy wyboru (z nazwy) — warianty przedmiotów do wyboru: student realizuje jeden wariant w miejsce pozycji planu
  (np. „Przedmiot wybieralny II” → „Przedmiot wybieralny II - Historia matematyki”);
- pozostałe (części planu zawarte w pełnych planach, bloki robocze, puste) — pomijane w planie osoby.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

PLAN = "plan"  # plan wspólny: przedmioty obowiązkowe każdej osoby na kierunku
SPECIALITY = "specjalnosc"  # specjalność do wyboru (pełny plan albo dodatek do planu wspólnego)
ELECTIVE = "wybieralne"  # grupa wariantów przedmiotów do wyboru
SKIPPED = "pominiety"  # pusty, część pełnego planu albo blok roboczy

FULL_SHARE = 0.85
# Grupy przedmiotów do wyboru: „Podgrupa modułów wybieralnych”, „Moduły wybierane - języki obce”, „Przedmioty do
# wyboru - semestr 5”, „Zajęcia humanistyczno-społeczne wybieralne”, „Wykład monograficzny”, „Język obcy”,
# „Terminologia logistyczna w języku obcym”, „Praca dyplomowa” (warianty: „w zakresie finansów”, „… rachunkowości”).
_ELECTIVE = re.compile(r"\b(?:wybieraln|wybieran|do\s+wyboru|obieraln|języ|monograficzn|humanistyczn)"
                       r"|^praca\s+dyplomowa$|^wf$|\bwychowani\w*\s+fizyczn", re.IGNORECASE)
# Części wspólne i ramowe: „Przedmioty wspólne (bez specjalności)”, „Zajęcia wspólne”, „Przedm. ogólne”, „Program
# ramowy”, „Pełny proogram ramowy” (sic), „Wzorcowa”.
_COMMON = re.compile(r"\b(?:wspóln|ogóln|ramow|wzorcow)", re.IGNORECASE)  # nie „Programowanie maszyn CNC”


@dataclass(frozen=True)
class BlockInfo:
    ident: str  # S z KRK
    name: str
    ects: float  # suma ECTS wierszy planu bloku
    rows: int  # liczba wierszy planu


@dataclass
class Kinds:
    """Wynik klasyfikacji bloków jednego programu (kierunek, stopień, forma, cykl)."""

    kinds: dict[str, str] = field(default_factory=dict)  # S → rodzaj
    aliases: dict[str, str] = field(default_factory=dict)  # S bloku o tej samej nazwie co specjalność → jej S

    @property
    def base(self) -> str | None:
        return next((ident for ident, kind in self.kinds.items() if kind == PLAN), None)

    def of(self, kind: str) -> list[str]:
        return [ident for ident, found in self.kinds.items() if found == kind]


def _order(block: BlockInfo) -> tuple[int, str]:
    return (int(block.ident), block.ident) if block.ident.isdigit() else (0, block.ident)


def classify(blocks: list[BlockInfo]) -> Kinds:
    result = Kinds({block.ident: SKIPPED for block in blocks})
    filled = sorted((block for block in blocks if block.rows), key=_order)
    if not filled:
        return result
    top = max(block.ects for block in filled)
    electives = [block for block in filled if _ELECTIVE.search(block.name)]
    commons = [block for block in filled if block not in electives and _COMMON.search(block.name)]
    plain = [block for block in filled if block not in electives and block not in commons]
    full = [block for block in plain if top <= 0 or block.ects >= FULL_SHARE * top]
    for block in electives:
        result.kinds[block.ident] = ELECTIVE
    if full:
        unique: dict[str, BlockInfo] = {}
        for block in full:
            if block.name in unique:  # ten sam plan dwa razy w spisie KRK („A i B”)
                result.aliases[block.ident] = unique[block.name].ident
            else:
                unique[block.name] = block
        kind = PLAN if len(unique) == 1 else SPECIALITY
        for block in unique.values():
            result.kinds[block.ident] = kind
        return result
    # Bez pełnych planów: część wspólna (największa) albo największy blok i dodatki specjalnościowe.
    pool = commons or plain or filled
    base = max(pool, key=lambda block: (block.ects, block.rows))
    result.kinds[base.ident] = PLAN
    addons = [block for block in plain if block is not base]
    for block in addons:
        # Jeden dodatek nie jest wyborem: należy do planu wspólnego.
        result.kinds[block.ident] = SPECIALITY if len(addons) > 1 else PLAN
    return result
