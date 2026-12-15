"""Magazyn studiów (data/studia.sqlite): plany i karty przedmiotów z publicznego KRK, programy z uchwał Senatu,
mapowanie programów USOS. Uruchom z katalogu projektu:

  .venv\\Scripts\\python.exe -I -m prz_asystent.studia spis [2026 …]          # spis KRK → data/raw/krk/spis-<rok>.json
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia plany [--wydzialy E F]   # strony planów aktywnych roczników
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia karty --wydzialy WCh WMT  # karty (kody KRK albo skróty)
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia efekty                   # efekty kierunkowe bloków (EFK=T)
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia wydzialy                 # formularze, zagadnienia, Szkoła Dokt.
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia usos                     # słownik programów USOS → kierunki KRK
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia terminy                  # semestry z kalendarza USOS
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia buduj                    # data/studia.sqlite z pobranych plików
  .venv\\Scripts\\python.exe -I -m prz_asystent.studia pokaz informatyka        # programy, bloki i przedmioty kierunku

Pobieranie jest jednorazowe (bez harmonogramu), wznawialne i po jednym wydziale (kod KRK: B, C, E, F, K, M, Z).
"""

from __future__ import annotations

import argparse
import sys

from . import krk, pobieranie


def link_topics() -> int:
    """Tabela `zagadnienia_powiazania`: zagadnienia dyplomowe powiązane z przedmiotami planu kierunku i stopnia."""
    from ..answering.tools import save_links
    from .store import Studia

    linked, total = save_links(Studia())
    print(f"Zagadnienia powiązane z przedmiotami: {linked} z {total}.")
    return 0


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Magazyn studiów: plany i karty przedmiotów z KRK.")
    commands = parser.add_subparsers(dest="command", required=True)
    spis = commands.add_parser("spis", help="spis KRK (bez treści planów i kart)")
    spis.add_argument("cykle", nargs="*", default=["2023", "2024", "2025", "2026"])
    for name, text in (("plany", "strony planów bloków aktywnych roczników"),
                       ("karty", "karty przedmiotów z planów (z deduplikacją po cyklach)")):
        command = commands.add_parser(name, help=text)
        command.add_argument("--wydzialy", nargs="*", default=None,
                             help="kody wydziałów w KRK albo skróty, np. E F albo WCh WMT")
        command.add_argument("--cykle", nargs="*", default=None, help="lata rozpoczęcia cykli, np. 2026")
        command.add_argument("--limit", type=int, default=None, help="najwyżej tyle nowych pobrań")
    borrowed = commands.add_parser("karty-rocznikow",
                                   help="karty rocznika w miejsce kart pożyczonych z innego cyklu (osoby z właściwej "
                                        "strony KRK); magazyn od razu, bez przebudowy")
    borrowed.add_argument("--wydzialy", nargs="*", default=None, help="skróty albo kody wydziałów, np. WMiFS WEiI")
    borrowed.add_argument("--cykle", nargs="*", default=None, help="lata rozpoczęcia cykli, np. 2025 2024")
    borrowed.add_argument("--limit", type=int, default=None, help="najwyżej tyle nowych pobrań")
    commands.add_parser("usos", help="słownik programów USOS i mapowanie na kierunki KRK")
    commands.add_parser("terminy", help="cykle dydaktyczne (daty semestrów) z publicznego USOS API")
    faculties = commands.add_parser("wydzialy",
                                    help="formularze i zagadnienia na egzamin dyplomowy (corpus/wydzialy.yaml)")
    faculties.add_argument("--bez-krk", action="store_true", help="bez modułu zagadnień dyplomowych KRK")
    outcomes = commands.add_parser("efekty", help="efekty kierunkowe bloków aktywnych roczników (KRK, EFK=T)")
    outcomes.add_argument("--wydzialy", nargs="*", default=None, help="kody wydziałów w KRK albo skróty")
    outcomes.add_argument("--limit", type=int, default=None, help="najwyżej tyle nowych pobrań")
    commands.add_parser("buduj", help="zbuduj data/studia.sqlite z pobranych plików")
    titles = commands.add_parser("tytuly", help="tytuły formularzy wzięte z nazw plików: propozycje Bielika do "
                                                "corpus/formularze-tytuly.yaml (przegląd) albo --zastosuj")
    titles.add_argument("--zastosuj", action="store_true", help="nałóż tytuły na magazyn (bez przebudowy)")
    commands.add_parser("powiazania", help="powiąż zagadnienia dyplomowe z przedmiotami kierunków (trener obrony)")
    show = commands.add_parser("pokaz", help="programy, bloki i przedmioty kierunku")
    show.add_argument("kierunek")
    args = parser.parse_args(argv)

    if args.command == "spis":
        for cycle in args.cykle:
            print(f"Zapisano {krk.save(krk.spis(cycle)).as_posix()}")
        return 0
    if args.command in ("plany", "karty"):
        blocks = pobieranie.active_blocks(pobieranie.load_spis(), pobieranie.faculty_codes(args.wydzialy),
                                          args.cykle)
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
    if args.command == "karty-rocznikow":
        from .dociaganie import coverage, differing_people, run_borrowed

        counts = run_borrowed(args.wydzialy, args.cykle, args.limit)
        print(f"Karty rocznika: pobrane {counts['pobrane']}, już były {counts.get('pominiete', 0)}, zadań "
              f"{counts['zadania']}, z innymi osobami niż karta pożyczona: {counts['osoby_inne']}")
        for cycle, own, other in coverage():
            print(f"  {cycle}: własne {own}, pożyczone {other}")
        pairs, differ = differing_people()
        print(f"  pary kart własnych w kolejnych cyklach: {pairs}, z innymi osobami: {differ}")
        from .dociaganie import update_report

        update_report()
        return 0
    if args.command == "wydzialy":
        from ..corpus.http import PoliteClient
        from . import wydzialy

        site = PoliteClient(min_interval_s=1.5)
        client = None if args.bez_krk else pobieranie.KrkClient()
        try:
            counts = wydzialy.download(wydzialy.load_config(), site, client)
        finally:
            site.close()
            if client is not None:
                client.close()
        print("Strony wydziałów i zagadnienia:", ", ".join(f"{key} {value}" for key, value in sorted(counts.items())))
        return 0
    if args.command == "efekty":
        blocks = pobieranie.active_blocks(pobieranie.load_spis(), pobieranie.faculty_codes(args.wydzialy))
        client = pobieranie.KrkClient()
        try:
            fetched, skipped = pobieranie.download_outcomes(blocks, client, limit=args.limit)
        finally:
            client.close()
        print(f"Efekty kierunkowe: pobrane {fetched}, już były {skipped}, bloków {len(blocks)}")
        return 0
    if args.command == "terminy":
        from .usos import download_terms

        return download_terms()
    if args.command == "usos":
        from .usos import build_mapping

        return build_mapping()
    if args.command == "powiazania":
        return link_topics()
    if args.command == "tytuly":
        from ..config import Settings
        from . import tytuly

        settings = Settings()
        if args.zastosuj:
            print(f"Tytuły do wyświetlania: {tytuly.apply(settings.studia_db)} formularzy")
            return 0
        from ..llm import LLMClient

        rows = tytuly.candidates(settings.studia_db)
        llm = LLMClient(settings)
        proposals = tytuly.propose(llm, rows)
        tytuly.write(proposals)
        changed = sum(item["tytul"] != item["bylo"] for item in proposals)
        print(f"Tytułów z nazw plików: {len(rows)}, zmienionych przez model: {changed} → {tytuly.TITLES_PATH} "
              f"(koszt ok. {llm.usage.cost_usd(settings.llm_price_usd_per_mtok):.3f} USD)")
        return 0
    if args.command == "buduj":
        from .budowa import build

        return build() or link_topics()
    from .budowa import show_programme

    return show_programme(args.kierunek)


if __name__ == "__main__":
    raise SystemExit(main())
