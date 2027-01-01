import pytest

from app.agent.answer_agent import build_citation_id
from app.guardrails.citation_validator import validate_citations
from app.guardrails.output_validator import validate_output
from app.guardrails.pii_redactor import redact_evidence, redact_text

KAN_10 = {"source": "jira", "content": {"issue_key": "KAN-10", "summary": "Docs"}}


@pytest.mark.parametrize(
    "text, expected",
    [
        ("call 9876543210", "call [REDACTED PHONE]"),
        ("call +91 98765 43210", "call [REDACTED PHONE]"),
        ("call +1 415 555 0100", "call [REDACTED PHONE]"),
        ("mail a.b@example.com", "mail [REDACTED EMAIL]"),
        ("host 10.0.0.1", "host [REDACTED IP]"),
        ("key sk-abcdefghij1234567890", "key [REDACTED API KEY]"),
        ("Release on 2026-09-20 10:30", "Release on 2026-09-20 10:30"),
        ("Order 1234567890", "Order 1234567890"),
    ],
)
def test_redaction(text, expected):
    assert redact_text(text) == expected


def test_redaction_reaches_nested_values_and_keeps_the_original():
    evidence = [{"source": "jira", "content": {"notes": [{"by": "a@example.com"}]}}]
    redacted = redact_evidence(evidence)
    assert redacted[0]["content"]["notes"][0]["by"] == "[REDACTED EMAIL]"
    assert evidence[0]["content"]["notes"][0]["by"] == "a@example.com"


def test_citation_must_match_the_whole_key():
    assert validate_citations("Docs [JIRA: KAN-10]", [KAN_10])["passed"] is True
    assert validate_citations("Docs [jira:kan-10]", [KAN_10])["passed"] is True
    assert validate_citations("Docs [JIRA: KAN-1]", [KAN_10])["passed"] is False


def test_email_subject_with_brackets_can_be_cited():
    mail = {"source": "gmail", "content": {"subject": "[Jira] KAN-1 updated"}}
    label = build_citation_id("gmail", mail, 1)
    assert label == "GMAIL: (Jira) KAN-1 updated"
    assert validate_citations(f"Updated [{label}]", [mail])["passed"] is True


def evidence(text, **fields):
    return [{"source": "rag", "content": {"content": text, "due_date": None, **fields}}]


@pytest.mark.parametrize(
    "answer, found, passed",
    [
        ("KAN-2 is a blocker", evidence("No confirmed blocker is documented."), False),
        ("KAN-2 is a blocker", evidence("KAN-2 is blocked by hosting."), True),
        ("No blockers were found", evidence("All tasks are To Do."), True),
        ("The deadline is Friday", evidence("Nothing planned yet."), False),
        ("The deadline is Friday", evidence("Plan", due_date="2026-09-18"), True),
        ("The login page is done", evidence("Login page: To Do"), False),
        ("The login page is done", evidence("Login page: Done"), True),
    ],
)
def test_claims_need_evidence(answer, found, passed):
    assert validate_output(answer, found)["passed"] is passed
