from fastapi import APIRouter

from ..llm.parser import parse_task_text
from ..schemas import ParsedTask, ParseRequest

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post("/parse", response_model=ParsedTask)
def parse(data: ParseRequest) -> ParsedTask:
    """Turn a free-text sentence into a task proposal.

    This never persists anything — it hands back a suggestion for the client
    to show the user before they confirm it as a real task. It also never
    raises: parse_task_text degrades to a deterministic fallback on any LLM
    failure, so this endpoint always returns 200.
    """
    return parse_task_text(data.text)
