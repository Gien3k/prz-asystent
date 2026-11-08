"""Drugi, niezależny odczyt dat wejścia w życie: Bielik czyta nagłówek i końcowe przepisy aktów.

Wyniki trafiają do corpus/llm_dates.yaml, a raport porównuje je z odczytem regułami.
Bielik cytuje daty tak, jak są zapisane w tekście; na daty zamienia je nasz parser. Wymuszony format
ISO (RRRR-MM-DD) psuł mu daty, bo po polsku zaczyna od dnia: z „25 marca 2021” robił „2503-03-25”.

Uruchom z katalogu projektu:  .venv\\Scripts\\python.exe -I -m prz_asystent.corpus.llm_dates
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

from ..config import Settings
from ..llm import LLMClient, LLMError
from . import acts, pdftext
from .inventory import Document, load
from .sync import CORPUS_DIR

RESULTS_PATH = CORPUS_DIR / "llm_dates.yaml"
_HEADER_CHARS = 350
_BEFORE_CLAUSE = 700
_AFTER_CLAUSE = 250

SYSTEM = (
    "Jesteś starannym asystentem prawnym. Czytasz fragmenty aktów prawnych Politechniki Rzeszowskiej "
    "i odczytujesz z nich daty. Nie zgadujesz: jeśli fragment czegoś nie mówi, zwracasz null."
)


class EffectiveClause(BaseModel):
    klauzula: str = Field(description="dosłowny cytat zdania, w którym akt określa swoje wejście w życie")
    termin: Literal["data", "z dniem podjęcia", "z dniem podpisania", "z dniem ogłoszenia", "inny"] = Field(
        description="„data”, gdy zdanie podaje konkretną datę; w przeciwnym razie zdarzenie, od którego akt "
        "wchodzi w życie"
    )
    data_wejscia: str | None = Field(
        description="data wejścia w życie zapisana dokładnie tak jak w tekście, np. „1 października 2026 r.”; "
        "null, gdy termin nie jest datą"
    )
    obowiazuje_do: str | None = Field(
        description="data z wyrażenia „z mocą obowiązującą do …” zapisana tak jak w tekście; null, gdy go nie ma"
    )
    wyjatki: str | None = Field(
        description="przepisy aktu z innym terminem wejścia w życie, np. „§ 1 pkt 2 od 1 października 2026 r.”, "
        "albo null"
    )


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    settings = Settings()
    client = LLMClient(settings)
    results: dict[str, dict] = {}
    for document in load(CORPUS_DIR / "inventory.yaml"):
        if not is_checked(document):
            continue
        messages = [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": _prompt(document, excerpt(document))},
        ]
        try:
            answer = client.structured(messages, EffectiveClause, max_tokens=400)
        except LLMError as error:
            results[document.id] = {"blad": str(error)}
            continue
        results[document.id] = answer.model_dump(mode="json")
        print(f"{document.act_kind} nr {document.act_number}: {answer.termin} {answer.data_wejscia or ''}")
    with RESULTS_PATH.open("w", encoding="utf-8") as file:
        file.write("# Plik generowany przez: python -m prz_asystent.corpus.llm_dates\n")
        yaml.safe_dump(results, file, allow_unicode=True, sort_keys=True)
    usage = client.usage
    print(
        f"Aktów: {len(results)}; zapytań do API: {usage.calls}, z pamięci: {usage.cached_calls}; "
        f"koszt ok. {usage.cost_usd(settings.llm_price_usd_per_mtok):.4f} USD"
    )
    return 0


def is_checked(document: Document) -> bool:
    return (
        document.source == "bip"
        and document.role in {"akt_bazowy", "zmiana"}
        and bool(document.path)
        and bool(document.text_layer)
    )


def excerpt(document: Document) -> str:
    """Nagłówek aktu i otoczenie głównej klauzuli o wejściu w życie (albo koniec tekstu, gdy jej brak)."""
    text = re.sub(r"\s+", " ", "\n".join(pdftext.extract_pages(Path(document.path)))).strip()
    header = text[:_HEADER_CHARS]
    span = acts.main_clause_span(text)
    if span is None:
        return f"{header} […] {text[-1200:]}"
    start, end = max(_HEADER_CHARS, span[0] - _BEFORE_CLAUSE), span[1] + _AFTER_CLAUSE
    return f"{header} […] {text[start:end]}"


def _prompt(document: Document, fragment: str) -> str:
    return (
        f"Fragment aktu ({document.act_kind} nr {document.act_number}): nagłówek i końcowe przepisy.\n\n"
        f"{fragment}\n\n"
        "Zacytuj zdanie o wejściu aktu w życie i odczytaj z niego termin, ewentualną datę "
        "„z mocą obowiązującą do” oraz wyjątki. Daty przepisuj dokładnie tak, jak są zapisane w tekście."
    )


if __name__ == "__main__":
    sys.exit(main())
