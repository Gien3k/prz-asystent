"""Strona „Stan danych” (co jest pobrane, a czego brakuje). Uruchom z katalogu projektu:
  .venv\\Scripts\\python.exe -I -m prz_asystent.status            # http://127.0.0.1:8003
  .venv\\Scripts\\python.exe -I -m prz_asystent.status --port 8004
"""

from __future__ import annotations

import argparse

import uvicorn

from .app import create_app


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Strona „Stan danych” asystenta regulaminów PRz.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8003)
    args = parser.parse_args(argv)
    uvicorn.run(create_app(), host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
