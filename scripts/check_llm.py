"""Sprawdza połączenie z Bielikiem przez API ustawione w pliku .env.

Uruchom z katalogu projektu:  .venv\\Scripts\\python.exe scripts\\check_llm.py
"""

from __future__ import annotations

import sys
import time
from datetime import date

import openai
from pydantic import BaseModel, Field

from prz_asystent.config import JsonMode, Settings
from prz_asystent.llm import LLMClient, LLMError

# Podpowiedzi do najczęstszych kodów błędów HTTP.
HINTS = {
    401: "token jest nieprawidłowy",
    402: "konto nie ma środków; trzeba doładować kredyty u dostawcy",
    403: "token nie ma uprawnienia do wywołań modeli albo nie zaakceptowano warunków modelu",
    404: "nieznana nazwa modelu lub dostawcy (LLM_MODEL)",
    429: "przekroczony limit zapytań, spróbuj za chwilę",
}

TITLE = (
    "Uchwała nr 28/2026 Senatu Politechniki Rzeszowskiej im. Ignacego Łukasiewicza z dnia "
    "30 kwietnia 2026 r. zmieniająca uchwałę nr 26/2021 Senatu Politechniki Rzeszowskiej "
    "im. Ignacego Łukasiewicza z dnia 29 kwietnia 2021 r. w sprawie przyjęcia Regulaminu "
    "studiów wyższych na Politechnice Rzeszowskiej"
)
EXPECTED = {"numer": "28/2026", "data_podjecia": date(2026, 4, 30), "zmieniany_akt": "26/2021"}


class ActMetadata(BaseModel):
    numer: str = Field(description="numer aktu, np. 28/2026")
    organ: str = Field(description="organ, który podjął akt")
    data_podjecia: date
    zmieniany_akt: str | None = Field(description="numer aktu zmienianego przez ten akt albo null")


def describe(error: Exception) -> str:
    if isinstance(error, openai.APIStatusError):
        hint = HINTS.get(error.status_code)
        return f"HTTP {error.status_code}: {hint}" if hint else f"HTTP {error.status_code}: {error}"
    return str(error)


def check_chat(client: LLMClient) -> bool:
    start = time.perf_counter()
    try:
        reply = client.chat(
            [{"role": "user", "content": "Wyjaśnij jednym zdaniem, czym jest tekst jednolity aktu prawnego."}],
            max_tokens=200,
        )
    except openai.APIError as error:
        print(f"[BŁĄD] zwykła odpowiedź: {describe(error)}")
        return False
    elapsed = time.perf_counter() - start
    print(f"[OK] zwykła odpowiedź ({elapsed:.1f} s, tokeny: {reply.prompt_tokens} → {reply.completion_tokens})")
    print(f"     {reply.text.strip()}")
    return True


def check_json(client: LLMClient, mode: JsonMode) -> bool:
    messages = [{"role": "user", "content": f"Odczytaj metadane z tytułu aktu prawnego:\n{TITLE}"}]
    start = time.perf_counter()
    try:
        result = client.structured(messages, ActMetadata)
    except (openai.APIError, LLMError) as error:
        print(f"[BŁĄD] JSON w trybie {mode}: {describe(error)}")
        return False
    elapsed = time.perf_counter() - start
    wrong = {key: getattr(result, key) for key, value in EXPECTED.items() if getattr(result, key) != value}
    if wrong:
        print(f"[BŁĄD] JSON w trybie {mode}: złe wartości {wrong}")
        return False
    print(f"[OK] JSON w trybie {mode} ({elapsed:.1f} s): {result.model_dump(mode='json')}")
    return True


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    # Test połączenia ma naprawdę zapytać API, więc pomija zapisane odpowiedzi.
    settings = Settings().model_copy(update={"llm_cache_dir": None})
    print(f"API:   {settings.llm_base_url}")
    print(f"Model: {settings.llm_model}\n")
    if not settings.llm_api_key.get_secret_value():
        print("Brak klucza API: uzupełnij LLM_API_KEY w pliku .env")
        return 1
    clients = [LLMClient(settings)]
    ok = check_chat(clients[0])
    working = []
    if ok:
        for mode in ("json_schema", "json_object", "prompt"):
            clients.append(LLMClient(settings.model_copy(update={"llm_json_mode": mode})))
            if check_json(clients[-1], mode):
                working.append(mode)
    tokens = sum(client.usage.prompt_tokens + client.usage.completion_tokens for client in clients)
    cost = sum(client.usage.cost_usd(settings.llm_price_usd_per_mtok) for client in clients)
    print(f"\nZużycie: {tokens} tokenów, ok. {cost:.4f} USD")
    if not working:
        return 1
    print(f"Zalecane ustawienie: LLM_JSON_MODE={working[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
