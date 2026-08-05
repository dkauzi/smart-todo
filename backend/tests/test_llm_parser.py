"""Tests for the LLM parser's happy path and every fallback trigger.

The Anthropic client is never called for real here — parse_task_text accepts
an injected `client`, so we hand it a MagicMock and assert on how the parser
reacts to different (simulated) API behaviours. This is the "mocked response
is fine" testing approach the exercise calls out for the AI logic.
"""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.llm import parser

NOW = datetime(2026, 8, 3, 8, 0, 0)


def _fake_settings(api_key=None):
    return SimpleNamespace(
        anthropic_api_key=api_key,
        anthropic_model="claude-haiku-4-5-20251001",
        anthropic_timeout_seconds=8.0,
    )


def test_falls_back_when_no_api_key(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(api_key=None))

    result = parser.parse_task_text("Buy milk tomorrow", now=NOW)

    assert result.source == "fallback"
    assert "not configured" in result.warning


def test_uses_llm_response_when_tool_call_succeeds(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(api_key="sk-test"))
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
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(api_key="sk-test"))
    fake_client = MagicMock()
    fake_client.messages.create.side_effect = RuntimeError("connection reset")

    result = parser.parse_task_text("Buy milk", now=NOW, client=fake_client)

    assert result.source == "fallback"
    assert "RuntimeError" in result.warning


def test_falls_back_when_response_has_no_tool_call(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(api_key="sk-test"))
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(type="text", text="oops")]
    )

    result = parser.parse_task_text("Buy milk", now=NOW, client=fake_client)

    assert result.source == "fallback"


def test_falls_back_when_title_missing(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(api_key="sk-test"))
    tool_block = SimpleNamespace(
        type="tool_use", input={"title": "  ", "due_date": None, "priority": None}
    )
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(content=[tool_block])

    result = parser.parse_task_text("Buy milk", now=NOW, client=fake_client)

    assert result.source == "fallback"


def test_invalid_priority_from_model_is_dropped_not_fatal(monkeypatch):
    monkeypatch.setattr(parser, "get_settings", lambda: _fake_settings(api_key="sk-test"))
    tool_block = SimpleNamespace(
        type="tool_use",
        input={"title": "Buy milk", "due_date": None, "priority": "super-urgent"},
    )
    fake_client = MagicMock()
    fake_client.messages.create.return_value = SimpleNamespace(content=[tool_block])

    result = parser.parse_task_text("Buy milk", now=NOW, client=fake_client)

    assert result.source == "llm"
    assert result.priority is None
