"""Spis dokumentów korpusu (corpus/inventory.yaml) i ręczne poprawki (corpus/overrides.yaml)."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel

Role = Literal[
    "akt_bazowy",  # akt przyjmujący lub wprowadzający regulację
    "zmiana",  # akt zmieniający
    "tekst_jednolity",  # oficjalny tekst jednolity
    "tekst",  # pełny tekst regulacji (np. załącznik), nieoznaczony jako tekst jednolity
    "tekst_ujednolicony",  # nieoficjalne aktualne brzmienie (np. z Kancelarii Sejmu)
    "zalacznik",  # normatywny załącznik do regulacji (np. kryteria, zasady)
    "formularz",  # wzory wniosków i oświadczeń: przydatne w pytaniach „jak złożyć…”
    "opinia",  # opinie i uzgodnienia samorządu studenckiego, bez mocy normatywnej
    "tlumaczenie",  # wersje angielskie, poza zakresem (system odpowiada po polsku)
    "inny",
]

# Role dokumentów, które trafią na oś czasu i do indeksu.
NORMATIVE_ROLES = {"akt_bazowy", "zmiana", "tekst_jednolity", "tekst", "tekst_ujednolicony", "zalacznik"}
DOWNLOADED_ROLES = NORMATIVE_ROLES | {"formularz"}


class Document(BaseModel):
    id: str
    work: str
    source: Literal["bip", "eli"]
    origin: str  # ścieżka strony BIP albo identyfikator ELI
    filename: str | None = None
    labels: list[str] = []
    role: Role
    act_kind: str | None = None
    act_number: str | None = None
    organ: str | None = None
    act_date: date | None = None
    amends: str | None = None
    cycle: str | None = None  # cykl kształcenia, dla aktów obowiązujących według rocznika
    label_valid_from: date | None = None  # „obowiązuje od” z opisu na BIP
    label_valid_to: date | None = None
    effective_clauses: list[str] = []  # klauzule o wejściu w życie odczytane z treści
    effective_from: date | None = None  # wejście w życie aktu
    applies_from: date | None = None  # od kiedy stosuje się nowe brzmienie, gdy inaczej niż wejście w życie
    applies_basis: str | None = None  # skąd wynika applies_from
    effective_until: date | None = None  # koniec obowiązywania przepisu czasowego
    effective_exceptions: list[str] = []  # inne terminy dla części przepisów
    transitional: list[str] = []  # fragmenty przepisów przejściowych do analizy w Etapie 4
    mentions_consolidated: bool = False  # akt wspomina tekst jednolity: może go zawierać w środku pliku
    pages: int | None = None
    text_layer: bool | None = None
    path: str | None = None  # ścieżka pobranego pliku względem katalogu projektu
    sha256: str | None = None
    note: str | None = None
    verified: bool = False  # metadane sprawdzone przez człowieka
    # Treść strony WWW jednostki (np. Centrum Języków Obcych), a nie akt prawny: nazwa jednostki i dzień pobrania
    # strony — na karcie podstawy prawnej i przy przepisie dla modelu.
    unit_info: str | None = None
    fetched: date | None = None


def save(documents: list[Document], path: Path) -> None:
    rows = [document.model_dump(mode="json", exclude_defaults=True) for document in documents]
    with path.open("w", encoding="utf-8") as file:
        file.write("# Plik generowany przez: python -m prz_asystent.corpus.sync\n")
        file.write("# Poprawki ręczne wpisuj do corpus/overrides.yaml, nie tutaj.\n")
        yaml.safe_dump(rows, file, allow_unicode=True, sort_keys=False, width=120)


def load(path: Path) -> list[Document]:
    with path.open(encoding="utf-8") as file:
        return [Document.model_validate(row) for row in yaml.safe_load(file) or []]


def apply_overrides(documents: list[Document], overrides: dict[str, dict[str, Any]]) -> list[Document]:
    """Nadpisuje pola dokumentów wartościami z overrides.yaml (klucz: id dokumentu)."""
    known = {document.id for document in documents}
    unknown = sorted(set(overrides) - known)
    if unknown:
        raise ValueError(f"overrides.yaml zawiera nieznane dokumenty: {', '.join(unknown)}")
    return [
        Document.model_validate({**document.model_dump(), **overrides[document.id]})
        if document.id in overrides
        else document
        for document in documents
    ]
