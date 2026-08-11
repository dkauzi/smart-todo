"""Tests for the LLM parser's happy path and every fallback trigger.

Both provider clients are injected — parse_task_text accepts `client`
(Anthropic-shaped) and `openrouter_client` (OpenAI-shaped) — so we hand them
MagicMocks and assert on how the parser reacts to different (simulated) API
behaviours. No network calls, no real key needed. This is the "mocked
response is fine" testing approach the exercise calls out for the AI logic.
"""
import json
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.llm import parser

NOW = datetime(2026, 8, 3, 8, 0, 0)


def _fake_settings(anthropic_key=None, openrouter_key=None):
    return SimpleNamespace(
        anthropic_api_key=anthropic_key,
        anthropic_model="claude-haiku-4-5-20251001",
        openrouter_api_key=openrouter_key,
        openrouter_model="anthropic/claude-haiku-4.5",
        llm_timeout_seconds=8.0,
    )


def _openrouter_response(payload: dict) -> SimpleNamespace:
    tool_call = SimpleNamespace(function=SimpleNamespace(arguments=json.dumps(payload)))
    message = SimpleNamespace(tool_calls=[tool_call])
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_falls_back_when_no_keys_configured(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings())

    result = parser.parse_task_text("Buy milk tomorrow", now=NOW)

    assert result.source == "fallback"
    assert "not configured" in result.warning


# --- Anthropic path ---------------------------------------------------------


def test_uses_llm_response_when_tool_call_succeeds(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(anthropic_key="sk-test"))
    tool_block = SimpleNamespace(
        type="tool_use",
        input={"title": "Submit taxes", "due_date": "2026-08-10T12:00:00", "priority": None},
    )
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(content=[tool_block])

    result = parser.parse_task_text(
        "submit taxes next monday at noon", now=NOW, client=fake_client
    )

    assert result.source == "llm"
    assert result.title == "Submit taxes"
    assert result.due_date == datetime(2026, 8, 10, 12, 0)
    call_kwargs = fake_client.messages.create.call_args.kwargs
    assert call_kwargs["tool_choice"] == {"type": "tool", "name": "extract_task"}
    assert call_kwargs["model"] == "claude-haiku-4-5-20251001"


def test_falls_back_when_api_call_raises(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(anthropic_key="sk-test"))
    fake_client = MagicMock()
    fake_client.messages.create.side_effect = RuntimeError("connection reset")

    result = parser.parse_task_text("Buy milk", now=NOW, client=fake_client)

    assert result.source == "fallback"
    assert "RuntimeError" in result.warning


def test_falls_back_when_response_has_no_tool_call(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(anthropic_key="sk-test"))
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="oops")]
    )

    result = parser.parse_task_text("Buy milk", now=NOW, client=fake_client)

    assert result.source == "fallback"


def test_falls_back_when_title_missing(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(anthropic_key="sk-test"))
    tool_block = SimpleNamespace(
        type="tool_use", input={"title": "  ", "due_date": None, "priority": None}
    )
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(content=[tool_block])

    result = parser.parse_task_text("Buy milk", now=NOW, client=fake_client)

    assert result.source == "fallback"


def test_invalid_priority_from_model_is_dropped_not_fatal(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(anthropic_key="sk-test"))
    tool_block = SimpleNamespace(
        type="tool_use",
        input={"title": "Buy milk", "due_date": None, "priority": "super-urgent"},
    )
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(content=[tool_block])

    result = parser.parse_task_text("Buy milk", now=NOW, client=fake_client)

    assert result.source == "llm"
    assert result.priority is None


# --- OpenRouter path ---------------------------------------------------------


def test_uses_openrouter_when_no_anthropic_key(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(openrouter_key="sk-or-test"))
    fake_or_client = MagicMock()
    fake_or_client.chat.completions.create.return_value = _openrouter_response(
        {"title": "Submit taxes", "due_date": "2026-08-10T12:00:00", "priority": "high"}
    )

    result = parser.parse_task_text(
        "submit taxes next monday at noon", now=NOW, openrouter_client=fake_or_client
    )

    assert result.source == "llm"
    assert result.title == "Submit taxes"
    assert result.priority == "high"
    call_kwargs = fake_or_client.chat.completions.create.call_args.kwargs
    assert call_kwargs["tool_choice"] == {"type": "function", "function": {"name": "extract_task"}}
    assert call_kwargs["model"] == "anthropic/claude-haiku-4.5"


def test_falls_back_when_openrouter_call_raises(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(openrouter_key="sk-or-test"))
    fake_or_client = MagicMock()
    fake_or_client.chat.completions.create.side_effect = RuntimeError("rate limited")

    result = parser.parse_task_text("Buy milk", now=NOW, openrouter_client=fake_or_client)

    assert result.source == "fallback"
    assert "RuntimeError" in result.warning


def test_falls_back_when_openrouter_response_has_no_tool_call(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(openrouter_key="sk-or-test"))
    fake_or_client = MagicMock()
    fake_or_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(tool_calls=None))]
    )

    result = parser.parse_task_text("Buy milk", now=NOW, openrouter_client=fake_or_client)

    assert result.source == "fallback"


def test_anthropic_takes_precedence_when_both_configured(monkeypatch):
    fake_settings = _fake_settings(anthropic_key="sk-test", openrouter_key="sk-or-test")
    monkeypatch.setattr(parser, "get_settings", lambda: fake_settings)
    tool_block = SimpleNamespace(
        type="tool_use", input={"title": "Buy milk", "due_date": None, "priority": None}
    )
    fake_anthropic_client = MagicMock()
    fake_anthropic_client.messages.create.return_value = SimpleNamespace(content=[tool_block])
    fake_or_client = MagicMock()

    result = parser.parse_task_text(
        "Buy milk", now=NOW, client=fake_anthropic_client, openrouter_client=fake_or_client
    )

    assert result.source == "llm"
    fake_or_client.chat.completions.create.assert_not_called()
