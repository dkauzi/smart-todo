from datetime import datetime

from app.llm.fallback import parse_task_text_fallback

# Fixed reference "now" so date-math assertions are deterministic. This is a
# Monday, which matters for the "next <weekday>" tests below.
NOW = datetime(2026, 8, 3, 8, 0, 0)


def test_relative_weekday_and_time_of_day():
    result = parse_task_text_fallback(
        "remind me to submit taxes next Monday at noon", NOW
    )
    assert result.title == "Submit taxes"
    assert result.due_date == datetime(2026, 8, 10, 12, 0)
    assert result.priority is None
    assert result.source == "fallback"


def test_tomorrow_defaults_to_9am():
    result = parse_task_text_fallback("Buy groceries tomorrow", NOW)
    assert result.title == "Buy groceries"
    assert result.due_date == datetime(2026, 8, 4, 9, 0)


def test_bare_weekday_without_next():
    result = parse_task_text_fallback("Team meeting Friday", NOW)
    assert result.title == "Team meeting"
    assert result.due_date == datetime(2026, 8, 7, 9, 0)


def test_explicit_time_with_am_pm():
    result = parse_task_text_fallback("Call the bank today at 5:30pm", NOW)
    assert result.due_date == datetime(2026, 8, 3, 17, 30)


def test_urgent_keyword_maps_to_high_priority():
    result = parse_task_text_fallback("Finish the report today, it's urgent", NOW)
    assert result.priority == "high"
    assert result.due_date.date() == NOW.date()
    assert result.title.startswith("Finish the report")


def test_low_priority_keyword():
    result = parse_task_text_fallback("Clean the garage sometime", NOW)
    assert result.priority == "low"
    assert result.due_date is None


def test_no_date_or_priority_mentioned():
    result = parse_task_text_fallback("Read a book", NOW)
    assert result.title == "Read a book"
    assert result.due_date is None
    assert result.priority is None


def test_warning_is_carried_through():
    result = parse_task_text_fallback("Read a book", NOW, warning="AI unavailable")
    assert result.warning == "AI unavailable"
    assert result.source == "fallback"
