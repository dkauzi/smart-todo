"""Deterministic, dependency-free natural-language parser.

This is the safety net for the LLM feature: it runs whenever no API key is
configured, the Anthropic call fails or times out, or the model returns
something we can't validate. It never raises — worst case it returns the
original text as the title with no date/priority, so the app is always usable
with zero external dependencies.

It intentionally only understands a small, well-tested vocabulary (today,
tomorrow, weekday names, "next <weekday>", a handful of time-of-day phrases,
and a few urgency keywords). It is not trying to be a general date parser —
that job belongs to the LLM path when it's available.
"""
import re
from datetime import datetime, timedelta

from ..schemas import ParsedTask

_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

_LEAD_PHRASES = [
    r"^remind me to\s+",
    r"^remember to\s+",
    r"^i need to\s+",
    r"^please\s+",
    r"^todo:?\s+",
]

_TIME_WORDS = {
    "noon": (12, 0),
    "midnight": (0, 0),
}

_TIME_PATTERN = re.compile(
    r"\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", re.IGNORECASE
)
_TIME_WORD_PATTERN = re.compile(r"\bat\s+(noon|midnight)\b", re.IGNORECASE)
_NEXT_WEEKDAY_PATTERN = re.compile(
    r"\b(next\s+)?(" + "|".join(_WEEKDAYS) + r")\b", re.IGNORECASE
)
_RELATIVE_DAY_PATTERN = re.compile(r"\b(today|tomorrow)\b", re.IGNORECASE)

_HIGH_PRIORITY_WORDS = ("urgent", "asap", "important", "critical", "immediately")
_LOW_PRIORITY_WORDS = ("sometime", "whenever", "no rush", "low priority", "eventually")


def _extract_time(text: str) -> tuple[int, int] | None:
    match = _TIME_WORD_PATTERN.search(text)
    if match:
        return _TIME_WORDS[match.group(1).lower()]

    match = _TIME_PATTERN.search(text)
    if not match:
        return None

    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    meridiem = (match.group(3) or "").lower()

    if meridiem == "pm" and hour != 12:
        hour += 12
    elif meridiem == "am" and hour == 12:
        hour = 0

    if hour > 23 or minute > 59:
        return None
    return hour, minute


def _extract_date(text: str, now: datetime) -> tuple[datetime | None, str | None]:
    """Returns (date, matched_span_text) so the caller can strip it from the title."""
    match = _RELATIVE_DAY_PATTERN.search(text)
    if match:
        offset = 0 if match.group(1).lower() == "today" else 1
        return now + timedelta(days=offset), match.group(0)

    match = _NEXT_WEEKDAY_PATTERN.search(text)
    if match:
        target_idx = _WEEKDAYS.index(match.group(2).lower())
        days_ahead = (target_idx - now.weekday()) % 7
        if days_ahead == 0:
            # Today *is* that weekday — "monday" or "next monday" said on a
            # Monday both mean the coming occurrence a week out, not today.
            days_ahead = 7
        return now + timedelta(days=days_ahead), match.group(0)

    return None, None


def _infer_priority(text: str) -> str | None:
    lowered = text.lower()
    if any(word in lowered for word in _HIGH_PRIORITY_WORDS):
        return "high"
    if any(word in lowered for word in _LOW_PRIORITY_WORDS):
        return "low"
    return None


def _clean_title(text: str, date_span: str | None) -> str:
    cleaned = text
    for phrase in _LEAD_PHRASES:
        cleaned = re.sub(phrase, "", cleaned, flags=re.IGNORECASE)

    cleaned = _TIME_WORD_PATTERN.sub("", cleaned)
    cleaned = _TIME_PATTERN.sub("", cleaned)
    if date_span:
        cleaned = re.sub(re.escape(date_span), "", cleaned, flags=re.IGNORECASE)

    # Tidy up leftover connective words and punctuation from removed phrases.
    cleaned = re.sub(r"\b(on|by|at|next)\s*$", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" .,-")
    return cleaned[:1].upper() + cleaned[1:] if cleaned else text.strip()


def parse_task_text_fallback(text: str, now: datetime, warning: str | None = None) -> ParsedTask:
    text = text.strip()
    date, date_span = _extract_date(text, now)
    time_parts = _extract_time(text)

    if date is not None and time_parts is not None:
        date = date.replace(hour=time_parts[0], minute=time_parts[1], second=0, microsecond=0)
    elif date is not None:
        date = date.replace(hour=9, minute=0, second=0, microsecond=0)

    title = _clean_title(text, date_span)
    priority = _infer_priority(text)

    return ParsedTask(
        title=title or text,
        due_date=date,
        priority=priority,
        source="fallback",
        warning=warning,
    )
