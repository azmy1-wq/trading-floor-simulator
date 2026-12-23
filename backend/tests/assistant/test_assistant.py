from collections.abc import Callable, Iterator, Sequence
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.modules.assistant import knowledge, providers, service
from app.modules.assistant.providers import (
    ClaudeProvider,
    ProviderError,
    RulesProvider,
    Situation,
    Turn,
)

URL = "/api/v1/assistant"


@pytest.fixture(autouse=True)
def without_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(RulesProvider, "pause", 0)


@pytest.fixture
def user(sign_up: Callable[..., dict[str, str]]) -> dict[str, str]:
    return sign_up("sami")


@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("What is the difference between a limit and a market order?", "**limit order**"),
        ("Explain TP/SL", "**stop-loss**"),
        ("Cross vs isolated margin?", "**Isolated margin**"),
        ("How do I read a candle?", "**candle**"),
        ("What is leverage?", "**Leverage**"),
        ("C'est quoi l'effet de levier ?", "**Leverage**"),
        ("How do streaks and the $100 card prize work? What is a streak?", "1,000 points"),
        ("What is the weather?", "no prepared answer"),
    ],
)
def test_prepared_answers(question: str, expected: str) -> None:
    assert expected in knowledge.answer(question)


def test_the_current_lesson_is_summarised() -> None:
    answer = knowledge.answer("Summarise this lesson", "Candles", ["Four prices"])
    assert "**Candles**" in answer and "- Four prices" in answer


def test_a_conversation_is_kept_then_cleared(client: TestClient, user: dict[str, str]) -> None:
    start = client.get(URL, headers=user).json()
    assert (start["mode"], start["messages"]) == ("rules", [])
    answer = client.post(f"{URL}/messages", json={"text": "What is RSI?"}, headers=user)
    assert answer.headers["x-answer-source"] == "rules" and "RSI" in answer.text
    messages = client.get(URL, headers=user).json()["messages"]
    assert [message["role"] for message in messages] == ["user", "assistant"]
    assert messages[1]["content"] == answer.text.strip()
    assert client.delete(URL, headers=user).status_code == 204
    assert client.get(URL, headers=user).json()["messages"] == []


def test_conversations_are_private(
    client: TestClient, user: dict[str, str], sign_up: Callable[..., dict[str, str]]
) -> None:
    client.post(f"{URL}/messages", json={"text": "What is RSI?"}, headers=user)
    assert client.get(URL, headers=sign_up("leila")).json()["messages"] == []


def test_clearing_does_not_reset_the_daily_limit(
    client: TestClient, user: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "assistant_daily_questions", 2)

    def ask() -> int:
        return client.post(f"{URL}/messages", json={"text": "RSI"}, headers=user).status_code

    assert [ask(), ask()] == [200, 200]
    client.delete(URL, headers=user)
    assert ask() == 409


def test_prepared_answers_replace_a_model_that_fails(
    client: TestClient, user: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    class Broken:
        mode = "model"

        def stream(self, turns: Sequence[Turn], situation: Situation) -> Iterator[str]:
            raise ProviderError("The model cannot be reached.")
            yield ""

    monkeypatch.setattr(service, "get_provider", Broken)
    answer = client.post(f"{URL}/messages", json={"text": "What is RSI?"}, headers=user).text
    assert "cannot be reached" in answer and "RSI" in answer
    assert client.get(URL, headers=user).json()["messages"][1]["source"] == "rules"


def test_what_the_model_receives(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: dict[str, Any] = {}

    class Stream:
        text_stream = ("Hello ", "Sami")

        def __enter__(self) -> "Stream":
            return self

        def __exit__(self, *_: object) -> None:
            return None

        def get_final_message(self) -> SimpleNamespace:
            return SimpleNamespace(stop_reason="end_turn")

    def stream(**request: Any) -> Stream:
        sent.update(request)
        return Stream()

    provider = ClaudeProvider("key", "claude-opus-5-6")
    monkeypatch.setattr(provider._client.beta.messages, "stream", stream)
    turns = [Turn("user", "Hi"), Turn("assistant", "Yes?"), Turn("user", "Explain")]
    situation = Situation("Candles", "Four prices.", ["One"], "Apple is at 100.00 USD.")
    assert "".join(provider.stream(turns, situation)) == "Hello Sami"
    assert [message["role"] for message in sent["messages"]] == ["user", "assistant", "user"]
    last = sent["messages"][-1]["content"]
    assert "Current lesson: Candles" in last and last.endswith("Explain")
    assert sent["system"] == providers.SYSTEM


def test_a_key_turns_the_model_on(monkeypatch: pytest.MonkeyPatch) -> None:
    from pydantic import SecretStr

    assert providers.get_provider().mode == "rules"
    monkeypatch.setattr(get_settings(), "anthropic_api_key", SecretStr("key"))
    assert providers.get_provider().mode == "model"
