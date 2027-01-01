"""Catches claims about blockers, deadlines and completion without evidence."""

import re
from typing import Any, Dict, List

NEGATED_BLOCKER = re.compile(
    r"\b(?:no|not|without|isn't|aren't)\b[^.\n]{0,60}?\bblock(?:er|ers|ed|ing)\b",
    re.IGNORECASE,
)
BLOCKER = re.compile(r"\bblock(?:er|ers|ed|ing)\b", re.IGNORECASE)

DEADLINE_CLAIM = re.compile(
    r"\b(?:deadline|due date|milestone)\s*(?:is|:|on)|\bdue (?:on|by)\b",
    re.IGNORECASE,
)
DEADLINE = re.compile(r"\b(?:deadline|due|milestone)\b", re.IGNORECASE)

COMPLETION_CLAIM = re.compile(
    r"\b(?:is|are|was|were|been)\s+(?:now\s+|already\s+|successfully\s+)?"
    r"(?:completed?|finished|done)\b",
    re.IGNORECASE,
)
COMPLETION = re.compile(r"\b(?:done|completed?|closed|resolved|finished)\b", re.IGNORECASE)


def _text(value: Any) -> str:
    """All values in the evidence. An empty field is not evidence."""
    if isinstance(value, dict):
        parts = [
            f"due {item}" if key == "due_date" and item else _text(item)
            for key, item in value.items()
            if key != "question"
        ]
        return "\n".join(part for part in parts if part)
    if isinstance(value, list):
        return "\n".join(_text(item) for item in value)
    return "" if value is None else str(value)


def validate_output(
    answer: str,
    evidence: List[Dict[str, Any]],
) -> Dict[str, Any]:
    if not answer or not answer.strip():
        return {"passed": False, "errors": ["Final answer is empty."]}

    found = _text(evidence)
    errors: List[str] = []

    # "No confirmed blocker" in a document is not evidence of a blocker.
    claims_blocker = BLOCKER.search(NEGATED_BLOCKER.sub("", answer))
    if claims_blocker and not BLOCKER.search(NEGATED_BLOCKER.sub("", found)):
        errors.append("The answer names a blocker, but no evidence does.")

    if DEADLINE_CLAIM.search(answer) and not DEADLINE.search(found):
        errors.append("The answer states a deadline, but no evidence does.")

    if COMPLETION_CLAIM.search(answer) and not COMPLETION.search(found):
        errors.append("The answer says work is complete, but no evidence does.")

    return {"passed": not errors, "errors": errors}
