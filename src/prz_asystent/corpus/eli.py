"""Akty prawa powszechnego z API ELI Kancelarii Sejmu (https://api.sejm.gov.pl/eli)."""

from __future__ import annotations

from typing import Any

from .http import PoliteClient

ELI_API = "https://api.sejm.gov.pl/eli"

# Rodzaje plików z tekstem aktu w API ELI.
PUBLISHED = "O"  # tekst ogłoszony w Dzienniku Ustaw
UNIFIED = "U"  # tekst ujednolicony przez Kancelarię Sejmu: aktualne brzmienie ze zmianami, nieoficjalny


def act(client: PoliteClient, eli: str) -> dict[str, Any]:
    response = client.get(f"{ELI_API}/acts/{eli}")
    if "json" not in response.headers.get("content-type", ""):
        raise RuntimeError(f"API ELI nie zwróciło JSON dla {eli} (możliwa blokada zapytań)")
    return response.json()


def text_file(metadata: dict[str, Any], file_type: str) -> str | None:
    """Nazwa pliku PDF danego rodzaju (np. O albo U) albo None, jeśli akt go nie ma."""
    return next(
        (text["fileName"] for text in metadata.get("texts", []) if text.get("type") == file_type), None
    )


def text_url(eli: str, file_type: str, filename: str) -> str:
    return f"{ELI_API}/acts/{eli}/text/{file_type}/{filename}"


def references(metadata: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    """Powiązane akty danego rodzaju, np. „Akty zmieniające” albo „Inf. o tekście jednolitym”."""
    return metadata.get("references", {}).get(kind, [])
