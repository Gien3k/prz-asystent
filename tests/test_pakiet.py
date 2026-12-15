"""Pliki danych pakietu (`pyproject.toml`, `package-data`): każdy plik spoza kodu w `src/prz_asystent` musi trafić do
instalacji — inaczej obraz Dockera (instalacja nieedytowalna) nie ma go, choć testy na źródłach przechodzą
(tak zniknął `dialog/leksykon.yaml`: „Nie udało się przygotować odpowiedzi” na każde pytanie)."""

from __future__ import annotations

import fnmatch
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "src" / "prz_asystent"


def test_pliki_danych_pakietu_sa_w_instalacji() -> None:
    patterns = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"][
        "package-data"]["prz_asystent"]
    missing = []
    for path in PACKAGE.rglob("*"):
        if not path.is_file() or path.suffix in (".py", ".pyc") or "__pycache__" in path.parts:
            continue
        relative = path.relative_to(PACKAGE).as_posix()
        if not any(fnmatch.fnmatch(relative, pattern) for pattern in patterns):
            missing.append(relative)
    assert not missing, f"pliki poza package-data (nie trafią do obrazu): {missing}"
