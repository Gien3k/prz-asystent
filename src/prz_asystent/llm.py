"""Klient modelu językowego przez API zgodne z OpenAI.

Ten sam kod obsługuje Bielika u dostawcy w chmurze i na lokalnym serwerze llama.cpp;
różnią się tylko ustawienia w `Settings`.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, TypeVar

from openai import OpenAI
from pydantic import BaseModel

from .config import JsonMode, Settings

Message = dict[str, str]
T = TypeVar("T", bound=BaseModel)
# Ponowienia odpowiedzi w JSON: odrobina losowości; ciąg pustych znaków na końcu to pętla modelu, nie treść.
RETRY_TEMPERATURE = 0.3
_RUNAWAY_WHITESPACE = re.compile(r"\s{40,}$")


class LLMError(RuntimeError):
    """Model nie zwrócił odpowiedzi w oczekiwanej postaci."""


@dataclass(frozen=True)
class Completion:
    text: str
    prompt_tokens: int | None
    completion_tokens: int | None
    finish_reason: str | None = None  # „length”: odpowiedź ucięta na limicie tokenów


@dataclass
class Usage:
    calls: int = 0
    cached_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0

    def cost_usd(self, price_per_mtok: float) -> float:
        return (self.prompt_tokens + self.completion_tokens) * price_per_mtok / 1_000_000


class LLMClient:
    def __init__(self, settings: Settings, client: Any | None = None) -> None:
        self.settings = settings
        self.usage = Usage()
        self._client = client or OpenAI(
            base_url=settings.llm_base_url,
            # Lokalny llama.cpp nie sprawdza klucza, ale biblioteka OpenAI wymaga niepustego.
            api_key=settings.llm_api_key.get_secret_value() or "brak",
            timeout=settings.llm_timeout_s,
            max_retries=settings.llm_max_retries,
            # PublicAI odrzuca zapytania bez rozpoznawalnego nagłówka User-Agent.
            default_headers={"User-Agent": "prz-asystent/0.1"},
        )

    def chat(
        self,
        messages: list[Message],
        *,
        temperature: float | None = None,
        max_tokens: int = 1024,
        response_format: dict[str, Any] | None = None,
        on_text: Callable[[str], None] | None = None,
        timeout: float | None = None,
    ) -> Completion:
        """Odpowiedź modelu. Z `on_text` odpowiedź płynie strumieniem: `on_text` dostaje cały dotychczasowy tekst
        po każdym fragmencie (odpowiedź z pamięci podręcznej — od razu w całości). `timeout`: najdłuższy czas tej
        odpowiedzi w sekundach (bez ponowień) — po nim LLMError."""
        request: dict[str, Any] = {
            "model": self.settings.llm_model,
            "messages": messages,
            "temperature": self.settings.llm_temperature if temperature is None else temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            request["response_format"] = response_format
        cache_file = self._cache_file(request)
        if cache_file is not None and cache_file.exists():
            self.usage.cached_calls += 1
            completion = Completion(**json.loads(cache_file.read_text(encoding="utf-8")))
            if on_text is not None:
                on_text(completion.text)
            return completion

        if timeout is not None and timeout <= 0:
            raise LLMError("przekroczony czas odpowiedzi modelu")
        try:
            completion = (self._create(request, timeout) if on_text is None
                          else self._stream(request, on_text, timeout))
        except LLMError:
            raise
        except Exception as error:
            if timeout is not None and "timeout" in type(error).__name__.lower() + str(error).lower():
                raise LLMError(f"przekroczony czas odpowiedzi modelu ({timeout:.0f} s)") from error
            # Błąd dostawcy (brak środków, limit zapytań, awaria): jak każdy błąd modelu — odpowiedź z danych karty
            # albo komunikat o niepowodzeniu, nie wyjątek do aplikacji.
            raise LLMError(f"błąd API modelu: {str(error)[:160]}") from error
        self.usage.calls += 1
        self.usage.prompt_tokens += completion.prompt_tokens or 0
        self.usage.completion_tokens += completion.completion_tokens or 0
        if cache_file is not None:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(asdict(completion), ensure_ascii=False), encoding="utf-8")
        return completion

    def _client_for(self, timeout: float | None) -> Any:
        """Klient z limitem czasu tej odpowiedzi i bez ponowień (ponowienie po przekroczeniu czasu go podwaja)."""
        if timeout is None or not hasattr(self._client, "with_options"):
            return self._client
        return self._client.with_options(timeout=timeout, max_retries=0)

    def _create(self, request: dict[str, Any], timeout: float | None = None) -> Completion:
        response = self._client_for(timeout).chat.completions.create(**request)
        usage = response.usage
        choice = response.choices[0]
        return Completion(
            text=choice.message.content or "",
            prompt_tokens=usage.prompt_tokens if usage else None,
            completion_tokens=usage.completion_tokens if usage else None,
            finish_reason=getattr(choice, "finish_reason", None),
        )

    def _stream(self, request: dict[str, Any], on_text: Callable[[str], None],
                timeout: float | None = None) -> Completion:
        text, usage, finish_reason = "", None, None
        started = time.perf_counter()
        chunks = self._client_for(timeout).chat.completions.create(**request, stream=True,
                                                                    stream_options={"include_usage": True})
        for chunk in chunks:
            if timeout is not None and time.perf_counter() - started > timeout:
                close = getattr(chunks, "close", None)
                if close is not None:
                    close()
                raise LLMError(f"przekroczony czas odpowiedzi modelu ({timeout:.0f} s)")
            usage = getattr(chunk, "usage", None) or usage
            for choice in chunk.choices or []:
                if choice.delta and choice.delta.content:
                    text += choice.delta.content
                    on_text(text)
                finish_reason = choice.finish_reason or finish_reason
        return Completion(text, usage.prompt_tokens if usage else None, usage.completion_tokens if usage else None,
                          finish_reason)

    def _cache_file(self, request: dict[str, Any]) -> Path | None:
        # Tylko odpowiedzi deterministyczne: przy temperaturze 0 to samo zapytanie daje tę samą odpowiedź.
        if self.settings.llm_cache_dir is None or request["temperature"] != 0:
            return None
        key = hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
        return self.settings.llm_cache_dir / f"{key}.json"

    def structured(
        self, messages: list[Message], schema: type[T], *, max_tokens: int = 1024, attempts: int = 2,
        on_text: Callable[[str], None] | None = None, deadline: float | None = None,
    ) -> T:
        """Zwraca odpowiedź modelu jako obiekt `schema`; przy błędnym JSON-ie prosi model o poprawkę.
        `on_text` dostaje surowy JSON na bieżąco (tylko pierwsza próba płynie strumieniem). `deadline`: najdłuższy
        czas wszystkich prób w sekundach — po nim LLMError (odpowiedź zastępcza po stronie wywołującego)."""
        messages = _with_schema_instruction(messages, schema)
        response_format = _response_format(schema, self.settings.llm_json_mode)
        error: ValueError | None = None
        started = time.perf_counter()
        for attempt in range(attempts):
            # Ponowienie z temperaturą 0 powtarza tę samą odpowiedź (także pętlę pustych linii w JSON-ie), więc
            # kolejne próby dostają odrobinę losowości.
            left = None if deadline is None else deadline - (time.perf_counter() - started)
            completion = self.chat(
                messages, temperature=0.0 if attempt == 0 else RETRY_TEMPERATURE, max_tokens=max_tokens,
                response_format=response_format, on_text=on_text if attempt == 0 else None, timeout=left,
            )
            try:
                return schema.model_validate(extract_json(completion.text))
            except ValueError as exc:  # obejmuje też pydantic.ValidationError
                error = exc
                if _RUNAWAY_WHITESPACE.search(completion.text):
                    # Gramatyka JSON po stronie serwera dopuszcza dowolnie wiele białych znaków i model potrafi w nich
                    # utknąć po pierwszym polu (także przy wyższej temperaturze). Ponawiamy bez niej i bez uciętej
                    # odpowiedzi w rozmowie — pokazana, była tylko powtarzana — za to z kolejnością pól wprost.
                    response_format = None
                    fields = ", ".join(f"„{name}”" for name in schema.model_fields)
                    messages = [*messages, {"role": "user", "content": (
                        f"Zwróć jeden obiekt JSON ze wszystkimi polami w tej kolejności: {fields}. Po każdym polu od "
                        f"razu wpisz następne, bez pustych linii.")}]
                    continue
                if completion.finish_reason == "length":
                    feedback = ("Ta odpowiedź przekroczyła limit długości i została ucięta. Zwróć cały obiekt JSON "
                                "jeszcze raz, wyraźnie krócej.")
                else:
                    feedback = f"Ta odpowiedź nie spełnia schematu ({exc}). Zwróć wyłącznie poprawiony obiekt JSON."
                messages = [
                    *messages,
                    {"role": "assistant", "content": completion.text},
                    {"role": "user", "content": feedback},
                ]
        raise LLMError(f"Brak poprawnego JSON-a po {attempts} próbach: {error}")


def extract_json(text: str) -> dict[str, Any]:
    """Zwraca pierwszy obiekt JSON z tekstu, także otoczonego komentarzem lub blokiem ```json."""
    decoder = json.JSONDecoder()
    start = text.find("{")
    while start != -1:
        try:
            value, _ = decoder.raw_decode(text, start)
            return value
        except json.JSONDecodeError:
            start = text.find("{", start + 1)
    raise ValueError("w odpowiedzi nie ma obiektu JSON")


def json_schema(schema: type[BaseModel]) -> dict[str, Any]:
    """Schemat JSON bez odwołań `$ref`: przy zagnieżdżonych modelach serwer PublicAI potrafił zwrócić sam
    obiekt zagnieżdżony zamiast całości, więc definicje wstawiamy w miejsce odwołań."""
    full = schema.model_json_schema()
    definitions = full.get("$defs", {})

    def resolve(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                return resolve(definitions[node["$ref"].rsplit("/", 1)[-1]])
            return {key: resolve(value) for key, value in node.items() if key != "$defs"}
        if isinstance(node, list):
            return [resolve(item) for item in node]
        return node

    return resolve(full)


def _with_schema_instruction(messages: list[Message], schema: type[BaseModel]) -> list[Message]:
    instruction = (
        "Odpowiedz wyłącznie jednym obiektem JSON zgodnym z tym schematem JSON Schema, "
        "bez komentarzy i bez bloku kodu:\n"
        + json.dumps(json_schema(schema), ensure_ascii=False)
    )
    # Część szablonów czatu przyjmuje tylko jedną wiadomość systemową, więc dopisujemy do istniejącej.
    if messages and messages[0]["role"] == "system":
        return [{"role": "system", "content": f"{messages[0]['content']}\n\n{instruction}"}, *messages[1:]]
    return [{"role": "system", "content": instruction}, *messages]


def _response_format(schema: type[BaseModel], mode: JsonMode) -> dict[str, Any] | None:
    if mode == "json_schema":
        return {
            "type": "json_schema",
            "json_schema": {"name": schema.__name__, "schema": json_schema(schema)},
        }
    if mode == "json_object":
        return {"type": "json_object"}
    return None
