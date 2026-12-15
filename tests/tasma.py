"""Taśma rozumienia (reports/plan-prawdziwe-ai.md, 9.1): pytest nie woła modelu — zrozumienie wiadomości dla
scenariuszy audytu i dawnych testów pochodzi z nagrania Bielika w `tests/data/tasmy/rozumienie.jsonl`.

Klucz wpisu to skrót bloku kontekstu (wiadomość użytkownika do modelu: konto, rozmowa, pokazane listy, wiadomość) —
ten sam stan i ta sama wiadomość dają ten sam wpis. Brak wpisu to błąd testu z instrukcją nagrania:
`.venv\\Scripts\\python.exe -I -m prz_asystent.evaluation nagraj` uruchamia testy z `TASMA_NAGRAJ=1`, a wtedy brakujące
wpisy pisze prawdziwy model (temperatura 0, pamięć podręczna odpowiedzi).
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TAPE = ROOT / "tests" / "data" / "tasmy" / "rozumienie.jsonl"
RECORD = "TASMA_NAGRAJ"
_LOCK = threading.Lock()
_ENTRIES: dict[str, dict[str, Any]] | None = None
_CLIENT: Any = None


def key(block: str) -> str:
    return hashlib.sha1(block.encode("utf-8")).hexdigest()[:16]


def _entries() -> dict[str, dict[str, Any]]:
    global _ENTRIES
    if _ENTRIES is None:
        _ENTRIES = {}
        if TAPE.exists():
            for line in TAPE.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    entry = json.loads(line)
                    _ENTRIES[entry["klucz"]] = entry
    return _ENTRIES


def _record(messages: list[dict[str, str]]) -> dict[str, Any]:
    """Nagranie: to samo wywołanie co w `dialog/rozumienie.zrozum` (polecenie, przykłady z banku, blok kontekstu)."""
    global _CLIENT
    from prz_asystent.config import Settings
    from prz_asystent.dialog import rozumienie
    from prz_asystent.llm import LLMClient, LLMError

    if _CLIENT is None:
        _CLIENT = LLMClient(Settings())
    content = messages[-1]["content"]
    found = None
    for deadline in (rozumienie.DEADLINE, 3 * rozumienie.DEADLINE):
        # Chwilowy błąd albo przeciążenie usługi nie trafia na taśmę: drugie podejście z dłuższym czasem, a po nim
        # błąd nagrania (wpis bez zrozumienia utrwaliłby awarię jako zachowanie modelu).
        try:
            found = rozumienie.clean(_CLIENT.structured(messages, rozumienie.Zrozumienie,
                                                        max_tokens=rozumienie.MAX_TOKENS, deadline=deadline))
            break
        except LLMError as error:
            failure = error
    if found is None:
        raise AssertionError(f"nagranie rozumienia nie powiodło się: {failure}")
    entry = {"klucz": key(content), "wiadomosc": content.rsplit("Wiadomość: ", 1)[-1], "blok": content,
             "zrozumienie": found.model_dump(exclude_defaults=True)}
    TAPE.parent.mkdir(parents=True, exist_ok=True)
    with TAPE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def understanding(messages: list[dict[str, str]], schema: Any) -> Any:
    """Zrozumienie z taśmy dla wiadomości do modelu; brak wpisu — nagranie (TASMA_NAGRAJ=1) albo błąd testu."""
    from prz_asystent.llm import LLMError

    block = messages[-1]["content"]
    with _LOCK:
        entry = _entries().get(key(block))
        if entry is None:
            if not os.environ.get(RECORD):
                raise AssertionError(
                    "Brak wpisu na taśmie rozumienia (tests/data/tasmy/rozumienie.jsonl) dla wiadomości "
                    f"„{block.rsplit('Wiadomość: ', 1)[-1][:120]}”. Nagraj taśmę z Bielikiem: "
                    ".venv\\Scripts\\python.exe -I -m prz_asystent.evaluation nagraj")
            entry = _entries()[key(block)] = _record(messages)
    if entry.get("zrozumienie") is None:
        raise LLMError("model nie zwrócił zrozumienia (nagrane)")
    return schema.model_validate(entry["zrozumienie"])
