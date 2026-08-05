"""LLM-backed natural-language task parser.

Design decisions (see README for the full write-up):

1. Structured output via forced tool-use, not free-text + regex. We hand the
   model a JSON schema and force it to call a single tool, so we never have to
   scrape a date out of prose — the model does that and hands back typed
   fields we can validate.
2. The "today's date" is injected into the system prompt so the model can
   resolve relative phrases ("next Monday", "tomorrow") against a fixed
   reference point instead of guessing.
3. Every failure mode — no API key, network error, timeout, malformed/
   unvalidatable response — falls back to the deterministic parser in
   fallback.py. The caller always gets a ParsedTask back; it never raises.
"""
import logging
from datetime import datetime
from typing import Any

import anthropic

from ..config import get_settings
from ..schemas import ParsedTask
from .fallback import parse_task_text_fallback

logger = logging.getLogger(__name__)

_EXTRACT_TASK_TOOL = {
    "name": "extract_task",
    "description": "Extract a structured to-do task from a natural-language sentence.",
    "input_schema": {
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
    },
}

_VALID_PRIORITIES = {"low", "medium", "high"}


def _system_prompt(now: datetime) -> str:
    return (
        "You extract a single to-do task from a short user sentence by calling "
        "the extract_task tool. Resolve relative dates (e.g. 'tomorrow', 'next "
        f"Monday') against today's date, which is {now.strftime('%A, %Y-%m-%d')} "
        f"({now.isoformat()}). If the sentence gives no date, return null for "
        "due_date rather than guessing. Never invent details that aren't implied "
        "by the sentence."
    )


def _client() -> anthropic.Anthropic | None:
    settings = get_settings()
    if not settings.anthropic_api_key:
        return None
    return anthropic.Anthropic(
        api_key=settings.anthropic_api_key,
        timeout=settings.anthropic_timeout_seconds,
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


def parse_task_text(
    text: str,
    *,
    now: datetime | None = None,
    client: anthropic.Anthropic | None = None,
) -> ParsedTask:
    now = now or datetime.utcnow()
    text = text.strip()

    active_client = client if client is not None else _client()
    if active_client is None:
        return parse_task_text_fallback(
            text, now, warning="AI parsing is not configured (no API key)"
        )

    try:
        settings = get_settings()
        message = active_client.messages.create(
            model=settings.anthropic_model,
            max_tokens=300,
            system=_system_prompt(now),
            tools=[_EXTRACT_TASK_TOOL],
            tool_choice={"type": "tool", "name": "extract_task"},
            messages=[{"role": "user", "content": text}],
        )
        tool_use = next((block for block in message.content if block.type == "tool_use"), None)
        if tool_use is None:
            raise ValueError("model response did not include a tool call")
        return _parse_tool_response(tool_use.input)
    except Exception as exc:  # noqa: BLE001 - any failure must degrade gracefully
        logger.warning("LLM task parsing failed, using fallback parser: %s", exc)
        warning = f"AI parsing unavailable ({type(exc).__name__}), used offline fallback"
        return parse_task_text_fallback(text, now, warning=warning)
