import re
from typing import Dict, Any, List


# ---------------------------------------------------------
# PII / SENSITIVE DATA PATTERNS
# ---------------------------------------------------------

EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)

API_KEY_PATTERN = re.compile(
    r"\b(?:"
    r"sk-[A-Za-z0-9_-]{10,}"
    r"|AIza[A-Za-z0-9_-]{20,}"
    r"|ghp_[A-Za-z0-9_]{20,}"
    r")\b"
)

# Indian mobile numbers, and international numbers written with a "+".
# A looser "any ten digits" pattern also hides dates such as 2026-09-20 10:30.
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+?91[\s-]?|0)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"
    r"|\+\d{1,3}(?:[\s-]?\d){7,12}(?!\d)"
)

IP_ADDRESS_PATTERN = re.compile(
    r"\b(?:\d{1,3}\.){3}\d{1,3}\b"
)


# ---------------------------------------------------------
# REDACT TEXT
# ---------------------------------------------------------

def redact_text(text: str) -> str:
    """
    Redact common PII and sensitive credentials.

    API keys are redacted before phone numbers so that
    numeric portions inside an API key are not incorrectly
    identified as phone numbers.
    """

    if not isinstance(text, str):
        return text

    redacted = text

    # -----------------------------------------------------
    # IMPORTANT:
    # API KEY MUST BE REDACTED BEFORE PHONE NUMBERS
    # -----------------------------------------------------

    redacted = API_KEY_PATTERN.sub(
        "[REDACTED API KEY]",
        redacted,
    )

    redacted = EMAIL_PATTERN.sub(
        "[REDACTED EMAIL]",
        redacted,
    )

    redacted = PHONE_PATTERN.sub(
        "[REDACTED PHONE]",
        redacted,
    )

    redacted = IP_ADDRESS_PATTERN.sub(
        "[REDACTED IP]",
        redacted,
    )

    return redacted


# ---------------------------------------------------------
# REDACT EVIDENCE
# ---------------------------------------------------------

def _redact(value: Any) -> Any:
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {key: _redact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def redact_evidence(
    evidence: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """
    Redact evidence at every level of nesting.

    The original evidence is not modified.
    """

    return [
        _redact(item)
        for item in evidence or []
        if isinstance(item, dict)
    ]
