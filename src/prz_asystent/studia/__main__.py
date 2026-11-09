"""Magazyn studiów (data/studia.sqlite): plany i karty przedmiotów z publicznego KRK, programy z uchwał Senatu,
mapowanie programów USOS. Uruchom z katalogu projektu:

  .venv\\Scripts\\python.exe -I -m prz_asystent.studia spis [2026 …]          # spis KRK → data/raw/krk/spis-<rok>.json
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia plany [--wydzialy E F]   # strony planów aktywnych roczników
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia karty --wydzialy E F     # karty przedmiotów (deduplikacja, priorytet)
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia usos                     # słownik programów USOS → kierunki KRK
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia buduj                    # data/studia.sqlite z pobranych plików
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia pokaz informatyka        # programy, bloki i przedmioty kierunku

Pobieranie jest jednorazowe (bez harmonogramu), wznawialne i po jednym wydziale (kod KRK: B, C, E, F, K, M, Z).
"""

from __future__ import annotations

import argparse
import sys

from . import krk, pobieranie


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Magazyn studiów: plany i karty przedmiotów z KRK.")
    commands = parser.add_subparsers(dest="command", required=True)
    spis = commands.add_parser("spis", help="spis KRK (bez treści planów i kart)")
    spis.add_argument("cykle", nargs="*", default=["2023", "2024", "2025", "2026"])
    for name, text in (("plany", "strony planów bloków aktywnych roczników"),
                       ("karty", "karty przedmiotów z planów (z deduplikacją po cyklach)")):
        command = commands.add_parser(name, help=text)
        command.add_argument("--wydzialy", nargs="*", default=None, help="kody wydziałów w KRK, np. E F")
        command.add_argument("--cykle", nargs="*", default=None, help="lata rozpoczęcia cykli, np. 2026")
        command.add_argument("--limit", type=int, default=None, help="najwyżej tyle nowych pobrań")
    commands.add_parser("usos", help="słownik programów USOS i mapowanie na kierunki KRK")
    commands.add_parser("buduj", help="zbuduj data/studia.sqlite z pobranych plików")
    show = commands.add_parser("pokaz", help="programy, bloki i przedmioty kierunku")
    show.add_argument("kierunek")
    args = parser.parse_args(argv)

    if args.command == "spis":
        for cycle in args.cykle:
            print(f"Zapisano {krk.save(krk.spis(cycle)).as_posix()}")
        return 0
    if args.command in ("plany", "karty"):
        blocks = pobieranie.active_blocks(pobieranie.load_spis(), args.wydzialy, args.cykle)
        client = pobieranie.KrkClient()
        try:
            if args.command == "plany":
                fetched, skipped = pobieranie.download_plans(blocks[: None if args.limit is None else args.limit],
                                                             client)
                print(f"Plany: pobrane {fetched}, już były {skipped}, bloków {len(blocks)}")
                return 0
            # Deduplikacja patrzy na wszystkie pobrane plany (także innych wydziałów), pobiera karty wskazanych.
            every = pobieranie.active_blocks(pobieranie.load_spis())
            plans = pobieranie.load_plans(every)
            missing = [block for block in blocks if block not in plans]
            if missing:
                print(f"Uwaga: brak {len(missing)} stron planów (najpierw `plany`); ich karty pominięte.")
            jobs = pobieranie.card_jobs(blocks, plans)
            fetched, skipped = pobieranie.download_cards(jobs, client, limit=args.limit)
            print(f"Karty: pobrane {fetched}, już były {skipped}, do pobrania w sumie {len(jobs)}")
        finally:
            client.close()
        return 0
    if args.command == "usos":
        from .usos import build_mapping

        return build_mapping()
    if args.command == "buduj":
        from .budowa import build

        return build()
    from .budowa import show_programme

    return show_programme(args.kierunek)


if __name__ == "__main__":
    raise SystemExit(main())
