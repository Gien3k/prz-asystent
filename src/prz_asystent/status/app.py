"""Aplikacja „Stan danych”: jedna strona i JSON ze stanem liczonym na żywo (bez modeli, bez logowania, tylko odczyt).
Działa osobno od asystenta, na własnym porcie (domyślnie 8003, tylko 127.0.0.1)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .inventory import collect

STATIC = Path(__file__).parent / "static"
FONTS = Path(__file__).parent.parent / "api" / "static" / "fonts"


def create_app(root: Path = Path(".")) -> FastAPI:
    app = FastAPI(title="Stan danych — asystent regulaminów PRz", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/", include_in_schema=False)
    def page() -> FileResponse:
        return FileResponse(STATIC / "stan.html", headers={"Cache-Control": "no-store"})

    @app.get("/api/stan")
    def state() -> dict[str, Any]:
        return collect(root)

    app.mount("/static/fonts", StaticFiles(directory=FONTS), name="fonts")
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
