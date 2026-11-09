from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from prz_asystent.config import Settings
from prz_asystent.llm import LLMClient, LLMError, extract_json


class FakeCompletions:
    """Udaje `client.chat.completions` z biblioteki OpenAI: zwraca kolejne przygotowane odpowiedzi."""

    def __init__(self, replies: list[str]) -> None:
        self.replies = list(replies)
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        message = SimpleNamespace(content=self.replies.pop(0))
        usage = SimpleNamespace(prompt_tokens=12, completion_tokens=7)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=usage)


def make_client(
    replies: list[str], json_mode: str = "json_schema", cache_dir=None
) -> tuple[LLMClient, FakeCompletions]:
    completions = FakeCompletions(replies)
    fake_openai = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    settings = Settings(_env_file=None, llm_api_key="test", llm_json_mode=json_mode, llm_cache_dir=cache_dir)
    return LLMClient(settings, client=fake_openai), completions


class Akt(BaseModel):
    numer: str
    rok: int


@pytest.mark.parametrize(
    "text",
    [
        '{"numer": "28/2026", "rok": 2026}',
        'Oto wynik:\n```json\n{"numer": "28/2026", "rok": 2026}\n```',
        'Wynik {niepoprawny} a potem {"numer": "28/2026", "rok": 2026} koniec',
    ],
)
def test_extract_json_finds_object(text):
    assert extract_json(text) == {"numer": "28/2026", "rok": 2026}


def test_extract_json_without_object_raises():
    with pytest.raises(ValueError):
        extract_json("brak danych")


def test_structured_sends_schema_and_validates():
    client, completions = make_client(['{"numer": "28/2026", "rok": 2026}'])

    result = client.structured([{"role": "user", "content": "x"}], Akt)

    assert result == Akt(numer="28/2026", rok=2026)
    response_format = completions.calls[0]["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["schema"]["title"] == "Akt"


def test_prompt_mode_sends_no_response_format():
    client, completions = make_client(['{"numer": "1/2020", "rok": 2020}'], json_mode="prompt")

    client.structured([{"role": "user", "content": "x"}], Akt)

    assert "response_format" not in completions.calls[0]


def test_structured_retries_with_error_feedback():
    client, completions = make_client(['{"numer": "28/2026"}', '{"numer": "28/2026", "rok": 2026}'])

    result = client.structured([{"role": "user", "content": "x"}], Akt)

    assert result.rok == 2026
    retry_messages = completions.calls[1]["messages"]
    assert retry_messages[-2] == {"role": "assistant", "content": '{"numer": "28/2026"}'}
    assert retry_messages[-1]["role"] == "user"


def test_structured_gives_up_after_attempts():
    client, _ = make_client(["nie wiem", "nadal nie wiem"])

    with pytest.raises(LLMError):
        client.structured([{"role": "user", "content": "x"}], Akt, attempts=2)


def test_deterministic_answers_are_cached_and_usage_counted(tmp_path):
    client, completions = make_client(['{"numer": "28/2026", "rok": 2026}'], cache_dir=tmp_path)

    first = client.structured([{"role": "user", "content": "x"}], Akt)
    second = client.structured([{"role": "user", "content": "x"}], Akt)  # bez drugiej odpowiedzi w atrapie

    assert first == second
    assert len(completions.calls) == 1
    assert (client.usage.calls, client.usage.cached_calls) == (1, 1)
    assert (client.usage.prompt_tokens, client.usage.completion_tokens) == (12, 7)
    assert client.usage.cost_usd(0.40) == pytest.approx(19 * 0.40 / 1_000_000)


def test_answers_with_temperature_are_not_cached(tmp_path):
    client, completions = make_client(["a", "b"], cache_dir=tmp_path)

    client.chat([{"role": "user", "content": "x"}], temperature=0.7)
    client.chat([{"role": "user", "content": "x"}], temperature=0.7)

    assert len(completions.calls) == 2
    assert not any(tmp_path.iterdir())


def test_schema_instruction_merges_into_existing_system_message():
    client, completions = make_client(['{"numer": "1/2020", "rok": 2020}'])

    client.structured(
        [{"role": "system", "content": "Jesteś asystentem."}, {"role": "user", "content": "x"}], Akt
    )

    messages = completions.calls[0]["messages"]
    assert [m["role"] for m in messages] == ["system", "user"]
    assert messages[0]["content"].startswith("Jesteś asystentem.")


def test_nested_schema_is_sent_without_references():
    class Item(BaseModel):
        nr: int

    class Outer(BaseModel):
        items: list[Item]

    client, completions = make_client(['{"items": [{"nr": 1}]}'])
    client.structured([{"role": "user", "content": "x"}], Outer)

    sent = completions.calls[0]["response_format"]["json_schema"]["schema"]
    assert "$ref" not in str(sent) and "$defs" not in sent
    assert sent["properties"]["items"]["items"]["properties"]["nr"]["type"] == "integer"


class StreamingCompletions(FakeCompletions):
    """Odpowiedź w kawałkach, jak przy `stream=True`, z liczbą tokenów w ostatnim fragmencie."""

    def create(self, **kwargs):
        self.calls.append(kwargs)
        text = self.replies.pop(0)
        pieces = [text[i:i + 5] for i in range(0, len(text), 5)]
        chunks = [SimpleNamespace(usage=None, choices=[SimpleNamespace(delta=SimpleNamespace(content=piece),
                                                                       finish_reason=None)]) for piece in pieces]
        chunks.append(SimpleNamespace(usage=SimpleNamespace(prompt_tokens=10, completion_tokens=4), choices=[]))
        return iter(chunks)


def test_streamed_answer_reports_growing_text_and_is_cached(tmp_path):
    completions = StreamingCompletions(['{"numer": "28/2026", "rok": 2026}'])
    settings = Settings(_env_file=None, llm_api_key="test", llm_cache_dir=tmp_path)
    client = LLMClient(settings, client=SimpleNamespace(chat=SimpleNamespace(completions=completions)))
    seen: list[str] = []

    result = client.structured([{"role": "user", "content": "x"}], Akt, on_text=seen.append)

    assert result.numer == "28/2026" and completions.calls[0]["stream"] is True
    assert seen[-1] == '{"numer": "28/2026", "rok": 2026}' and len(seen) > 1
    assert client.usage.prompt_tokens == 10
    again: list[str] = []
    client.structured([{"role": "user", "content": "x"}], Akt, on_text=again.append)
    assert again == ['{"numer": "28/2026", "rok": 2026}'] and client.usage.cached_calls == 1


def test_structured_retry_breaks_whitespace_loop():
    looped = '{"numer": "28/2026"' + "\n" * 60
    client, completions = make_client([looped, '{"numer": "28/2026", "rok": 2026}'])

    result = client.structured([{"role": "user", "content": "x"}], Akt)

    assert result.rok == 2026
    assert completions.calls[0]["temperature"] == 0.0 and completions.calls[1]["temperature"] == 0.3
    assert "w tej kolejności" in completions.calls[1]["messages"][-1]["content"]
    assert all(m["role"] != "assistant" for m in completions.calls[1]["messages"])
    assert "response_format" not in completions.calls[1]


class APITimeoutError(Exception):
    """Jak `openai.APITimeoutError`: klient przerwał odpowiedź po czasie."""


class TimedOpenAI:
    """Klient z `with_options`: zapamiętuje limit czasu i ponowienia; odpowiedź po czasie — APITimeoutError."""

    def __init__(self, slow: bool) -> None:
        self.slow = slow
        self.options: list[dict] = []
        self.chat = SimpleNamespace(completions=self)

    def with_options(self, **options):
        self.options.append(options)
        return self

    def create(self, **kwargs):
        if self.slow:
            raise APITimeoutError("Request timed out.")
        message = SimpleNamespace(content='{"numer": "28/2026", "rok": 2024}')
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None)


def test_deadline_limits_answer_without_retries():
    settings = Settings(_env_file=None, llm_api_key="test", llm_cache_dir=None)
    fast = TimedOpenAI(slow=False)
    assert LLMClient(settings, client=fast).structured([{"role": "user", "content": "Akt?"}], Akt,
                                                       deadline=15).rok == 2024
    assert fast.options and fast.options[0]["max_retries"] == 0 and 0 < fast.options[0]["timeout"] <= 15
    slow = TimedOpenAI(slow=True)
    with pytest.raises(LLMError, match="czas"):
        LLMClient(settings, client=slow).structured([{"role": "user", "content": "Akt?"}], Akt, deadline=15)
