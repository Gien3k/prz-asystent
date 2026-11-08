"""Odpowiedź na pytanie z wiersza poleceń.

Uruchom z katalogu projektu:
  .venv\\Scripts\\python.exe -I -m prz_asystent.answering "Czy po pierwszym roku mogę iść na dziekankę?"
  .venv\\Scripts\\python.exe -I -m prz_asystent.answering "Jaką średnią trzeba mieć na dyplom z wyróżnieniem?" --dzien 2023-05-21
"""

from __future__ import annotations

import argparse
import sys
from datetime import date

from .assistant import Assistant, Response
from .prompt import validity
from .question import polish_date


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Odpowiedź na pytanie o przepisy PRz według stanu prawnego na dzień.")
    parser.add_argument("pytanie")
    parser.add_argument("--dzien", type=date.fromisoformat, default=date.today(), help="stan prawny na dzień")
    parser.add_argument("--rocznik", help="cykl kształcenia, np. 2024/2025")
    args = parser.parse_args(argv)
    assistant = Assistant()
    show(assistant.ask(args.pytanie, args.dzien, args.rocznik))
    usage = assistant.llm.usage
    print(f"Model: {usage.calls} wywołań (+{usage.cached_calls} z pamięci podręcznej), "
          f"{usage.prompt_tokens + usage.completion_tokens} tokenów, "
          f"ok. {usage.cost_usd(assistant.llm.settings.llm_price_usd_per_mtok):.4f} USD")
    return 0


def show(response: Response) -> None:
    print(f"[{response.kind}] stan prawny na {polish_date(response.day)}"
          + (f", rocznik {response.cohort}" if response.cohort else ""))
    print()
    print(response.text)
    for title, lines in (("Przyjęto", response.notes), ("Ostrzeżenia", response.warnings),
                         ("Niezgodności wykryte przy sprawdzaniu", response.problems)):
        if lines:
            print(f"\n{title}:")
            print("\n".join(f"- {line}" for line in lines))
    if response.citations:
        print("\nPodstawa:")
        for citation in response.citations:
            source = citation.source
            print(f"[{source.number}] {source.heading} ({validity(source.hit)})")
            if citation.quote:
                print(f"    „{citation.quote}”")
    print("\nCzas: " + ", ".join(f"{name} {seconds:.1f} s" for name, seconds in response.seconds.items()))


if __name__ == "__main__":
    sys.exit(main())
