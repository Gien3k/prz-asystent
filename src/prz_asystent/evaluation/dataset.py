"""Zbiór pytań testowych: format, zapis i deterministyczny podział na część do strojenia i kontrolną."""

from __future__ import annotations

import hashlib
from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel

Category = Literal["prosta", "czasowa", "wieloprzepisowa", "bez_odpowiedzi", "rocznik", "potoczna"]
Behavior = Literal["odpowiedz", "odmowa", "dopytaj_o_rocznik"]
# Część kontrolna: ok. 40% pytań; na niej sprawdzamy wynik dopiero po strojeniu.
_CONTROL_SHARE = 4


class Gold(BaseModel):
    dzielo: str
    jednostka: str  # id przepisu, np. „§54/ust3”; przepis nadrzędny („§54”) obejmuje wszystkie ustępy


class Question(BaseModel):
    id: str
    kategoria: Category
    pytanie: str
    stan_na: date  # dzień, według którego ma być udzielona odpowiedź
    rocznik: str | None = None  # cykl kształcenia, np. „2024/2025”, gdy odpowiedź od niego zależy
    przepisy: list[Gold] = []
    dopuszczalne: list[Gold] = []  # też trafnie odpowiadają (z przeglądu cytatów); liczą się do trafności, niewymagane
    odpowiedz: str = ""
    kluczowe: list[str] = []  # fragmenty, które muszą paść w poprawnej odpowiedzi
    zachowanie: Behavior = "odpowiedz"
    zrodlo: Literal["generowane", "reczne"] = "generowane"
    podzial: Literal["strojenie", "kontrola"] | None = None
    uwagi: str | None = None


def split_of(question_id: str) -> str:
    """Stały podział po skrócie id: ten sam podział przy każdym uruchomieniu."""
    return "kontrola" if int(hashlib.sha256(question_id.encode()).hexdigest(), 16) % 10 < _CONTROL_SHARE else "strojenie"


def load(path: Path) -> list[Question]:
    with path.open(encoding="utf-8") as file:
        return [Question.model_validate(row) for row in yaml.safe_load(file) or []]


def save(questions: list[Question], path: Path, header: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [question.model_dump(mode="json", exclude_defaults=True) for question in questions]
    with path.open("w", encoding="utf-8") as file:
        file.write(header.rstrip() + "\n")
        yaml.safe_dump(rows, file, allow_unicode=True, sort_keys=False, width=120)
