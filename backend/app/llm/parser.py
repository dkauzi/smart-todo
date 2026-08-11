"""LLM-backed natural-language task parser.

Design decisions (see README for the full write-up):

1. Structured output via forced tool-use, not free-text + regex. We hand the
   model a JSON schema and force it to call a single tool, so we never have to
   scrape a date out of prose — the model does that and hands back typed
   fields we can validate.
2. The "today's date" is injected into the system prompt so the model can
   resolve relative phrases ("next Monday", "tomorrow") against a fixed
   reference point instead of guessing.
3. Two providers, tried in order, both calling the same Claude Haiku model:
   Anthropic directly if ANTHROPIC_API_KEY is set, else OpenRouter (an
   OpenAI-compatible gateway) if OPENROUTER_API_KEY is set instead. Useful if
   you only have one of the two keys on hand.
4. Every failure mode — no API key, network error, timeout, malformed/
   unvalidatable response — falls back to the deterministic parser in
   fallback.py. The caller always gets a ParsedTask back; it never raises.
"""
import json
import logging
from datetime import datetime
from typing import Any

import anthropic
from openai import OpenAI

from ..config import get_settings
from ..schemas import ParsedTask
from .fallback import parse_task_text_fallback

logger = logging.getLogger(__name__)

_TOOL_NAME = "extract_task"
_TOOL_DESCRIPTION = "Extract a structured to-do task from a natural-language sentence."
_TASK_PARAMETERS = {
    "type": "object",
    "properties": {
        "title": {
            "type": "string",
            "description": (
                "A short, imperative task title with date/time phrases "
                "removed, e.g. 'Submit taxes' not 'submit taxes next Monday at noon'."
            ),
        },
        "due_date": {
            "anyOf": [{"type": "string"}, {"type": "null"}],
            "description": (
                "ISO 8601 datetime (YYYY-MM-DDTHH:MM:SS) resolved against "
                "the reference date given in the system prompt, or null "
                "if no date/time is mentioned or implied."
            ),
        },
        "priority": {
            "anyOf": [
                {"type": "string", "enum": ["low", "medium", "high"]},
                {"type": "null"},
            ],
            "description": (
                "Only set if urgency is explicitly implied by the wording "
                "(e.g. 'urgent', 'asap', 'whenever'); otherwise null."
            ),
        },
    },
    "required": ["title", "due_date", "priority"],
}

# Anthropic's native tool-use shape.
_ANTHROPIC_TOOL = {
    "name": _TOOL_NAME,
    "description": _TOOL_DESCRIPTION,
    "input_schema": _TASK_PARAMETERS,
}

# OpenAI-compatible function-calling shape (OpenRouter, and anything else
# that speaks the OpenAI chat-completions API).
_OPENAI_TOOL = {
    "type": "function",
    "function": {
        "name": _TOOL_NAME,
        "description": _TOOL_DESCRIPTION,
        "parameters": _TASK_PARAMETERS,
    },
}

_VALID_PRIORITIES = {"low", "medium", "high"}


def _system_prompt(now: datetime) -> str:
    return (
        "You extract a single to-do task from a short user sentence by calling "
        f"the {_TOOL_NAME} tool. Resolve relative dates (e.g. 'tomorrow', 'next "
        f"Monday') against today's date, which is {now.strftime('%A, %Y-%m-%d')} "
        f"({now.isoformat()}). If the sentence gives no date, return null for "
        "due_date rather than guessing. Never invent details that aren't implied "
        "by the sentence."
    )


def _anthropic_client() -> anthropic.Anthropic | None:
    settings = get_settings()
    if not settings.anthropic_api_key:
        return None
    return anthropic.Anthropic(
        api_key=settings.anthropic_api_key,
        timeout=settings.llm_timeout_seconds,
    )


def _openrouter_client() -> OpenAI | None:
    settings = get_settings()
    if not settings.openrouter_api_key:
        return None
    return OpenAI(
        base_url="https://openrouter.ai/api/v1",
        api_key=settings.openrouter_api_key,
        timeout=settings.llm_timeout_seconds,
    )


def _parse_tool_response(payload: dict[str, Any]) -> ParsedTask:
    title = payload.get("title")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("model returned an empty or invalid title")

    due_date_raw = payload.get("due_date")
    due_date = datetime.fromisoformat(due_date_raw) if due_date_raw else None

    priority = payload.get("priority")
    if priority not in _VALID_PRIORITIES:
        priority = None

    return ParsedTask(title=title.strip(), due_date=due_date, priority=priority, source="llm")


def _call_anthropic(client: anthropic.Anthropic, text: str, now: datetime) -> ParsedTask:
    settings = get_settings()
    message = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=300,
        system=_system_prompt(now),
        tools=[_ANTHROPIC_TOOL],
        tool_choice={"type": "tool", "name": _TOOL_NAME},
        messages=[{"role": "user", "content": text}],
    )
    tool_use = next((block for block in message.content if block.type == "tool_use"), None)
    if tool_use is None:
        raise ValueError("model response did not include a tool call")
    return _parse_tool_response(tool_use.input)


def _call_openrouter(client: OpenAI, text: str, now: datetime) -> ParsedTask:
    settings = get_settings()
    response = client.chat.completions.create(
        model=settings.openrouter_model,
        messages=[
            {"role": "system", "content": _system_prompt(now)},
            {"role": "user", "content": text},
        ],
        tools=[_OPENAI_TOOL],
        tool_choice={"type": "function", "function": {"name": _TOOL_NAME}},
    )
    tool_calls = response.choices[0].message.tool_calls
    if not tool_calls:
        raise ValueError("model response did not include a tool call")
    payload = json.loads(tool_calls[0].function.arguments)
    return _parse_tool_response(payload)


def parse_task_text(
    text: str,
    *,
    now: datetime | None = None,
    client: anthropic.Anthropic | None = None,
    openrouter_client: OpenAI | None = None,
) -> ParsedTask:
    now = now or datetime.utcnow()
    text = text.strip()

    def degrade(exc: Exception) -> ParsedTask:
        logger.warning("LLM task parsing failed, using fallback parser: %s", exc)
        warning = f"AI parsing unavailable ({type(exc).__name__}), used offline fallback"
        return parse_task_text_fallback(text, now, warning=warning)

    active_anthropic = client if client is not None else _anthropic_client()
    if active_anthropic is not None:
        try:
            return _call_anthropic(active_anthropic, text, now)
        except Exception as exc:  # noqa: BLE001 - any failure must degrade gracefully
            return degrade(exc)

    active_openrouter = openrouter_client if openrouter_client is not None else _openrouter_client()
    if active_openrouter is not None:
        try:
            return _call_openrouter(active_openrouter, text, now)
        except Exception as exc:  # noqa: BLE001 - any failure must degrade gracefully
            return degrade(exc)

    return parse_task_text_fallback(text, now, warning="AI parsing is not configured (no API key)")
