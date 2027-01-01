"""Turns a request into an exact action, and runs it after approval.

`detect_action` only builds a proposal. The user sees every field of it
(recipient, title, text) and approves that exact proposal; `execute_action`
then runs it without interpreting the request again.
"""

import re
from typing import Any, Dict, Optional

from app.agent.state import AgentState
from app.config import jira_project_key
from app.tools.gmail import send_email
from app.tools.jira import (
    create_jira_issue,
    get_jira_issue_transitions,
    transition_jira_issue,
    update_jira_issue,
)

# Actions are recognised only at the start of a request, so a question such
# as "Who asked us to create a task?" stays a question.
_POLITE = r"^\s*(?:(?:please|kindly|can you|could you|i want to|i need to)\s+)*"

CREATE_ISSUE = re.compile(
    _POLITE + r"(?:create|add|make|raise|file)\s+(?:an?\s+|the\s+)?(?:new\s+)?"
    r"(?:jira\s+)?(?:task|issue|ticket|bug)\b",
    re.IGNORECASE,
)
UPDATE_ISSUE = re.compile(
    _POLITE + r"(?:update|change|move|set)\b.*?"
    r"(?:\bjira\b|\bissue\b|\btask\b|\bticket\b|\b[A-Z][A-Z0-9]+-\d+\b)",
    re.IGNORECASE,
)
SEND_EMAIL = re.compile(
    _POLITE + r"(?:(?:send|write)\s+(?:an?\s+|the\s+)?(?:e-?mail|mail)\b|e-?mail\s+)",
    re.IGNORECASE,
)

ISSUE_KEY = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b", re.IGNORECASE)


class InvalidRequest(ValueError):
    """The request is missing something the action needs."""


# =========================================================
# PROPOSAL
# =========================================================


def build_action(query: str) -> Optional[Dict[str, Any]]:
    """The action a request asks for, or None for an ordinary question."""
    if CREATE_ISSUE.search(query):
        return {"type": "create_jira_issue", **_parse_new_issue(query)}
    if SEND_EMAIL.search(query):
        return {"type": "send_email", **_parse_email_request(query)}
    if UPDATE_ISSUE.search(query):
        return {"type": "update_jira_issue", **_parse_issue_update(query)}
    return None


def detect_action(state: AgentState) -> AgentState:
    query = state.get("user_query", "").strip()
    try:
        action = build_action(query)
    except InvalidRequest as error:
        return {
            **state,
            "requested_action": None,
            "requires_approval": False,
            "answer": str(error),
            "error": str(error),
        }
    return {
        **state,
        "requested_action": action,
        "requires_approval": action is not None,
        "action_result": None,
    }


def _parse_new_issue(query: str) -> Dict[str, str]:
    rest = CREATE_ISSUE.sub("", query, count=1).strip()
    rest = re.sub(
        r"^(?:in|on)\s+(?:jira|project\s+\w+)\b", "", rest, flags=re.IGNORECASE
    ).strip()

    description = ""
    match = re.search(r"\bdescription\s*:\s*(.+)$", rest, re.IGNORECASE | re.DOTALL)
    if match:
        description = match.group(1).strip()
        rest = rest[: match.start()].strip(" ,;")

    title = re.sub(
        r"^(?:(?:for|to|about|called|named|titled|title|summary|with)\b|[:\-,\s])+",
        "",
        rest,
        flags=re.IGNORECASE,
    )
    title = re.sub(r"^the\s+", "", title, flags=re.IGNORECASE).strip(" .\"'")
    if not title:
        raise InvalidRequest(
            "What should the task be called? For example: "
            "'Create a Jira task to add password reset'."
        )
    title = title[0].upper() + title[1:]
    return {
        "project_key": jira_project_key(),
        "summary": title[:250],
        "description": description or f"Created from the request: {query}",
    }


def _parse_issue_update(query: str) -> Dict[str, str]:
    key = ISSUE_KEY.search(query)
    if not key:
        raise InvalidRequest(
            "Which issue should I update? Please include its key, such as KAN-10."
        )
    issue_key = key.group(0).upper()

    summary = re.search(r"\b(?:summary|title)\s+to\s+(.+)$", query, re.IGNORECASE)
    if summary:
        return {
            "issue_key": issue_key,
            "field": "summary",
            "value": summary.group(1).strip(" \"'"),
        }

    status = re.search(r"\bstatus\s+to\s+(.+)$", query, re.IGNORECASE) or re.search(
        r"\bmove\b.*?\bto\s+(.+)$", query, re.IGNORECASE
    )
    if status:
        return {
            "issue_key": issue_key,
            "field": "status",
            "value": status.group(1).strip(" .\"'"),
        }

    raise InvalidRequest(
        "I can change the summary or the status. For example: "
        f"'Update {issue_key} status to Done'."
    )


def _parse_email_request(query: str) -> Dict[str, str]:
    """Read recipient, subject and message from a request.

    Works with and without colons:
        Send an email to a@example.com subject: Update message: We are on track.
        Send an email to a@example.com with subject Update and message We are on track.
        Send an email to a@example.com saying we are on track.
    """
    text = query.strip()

    recipient = re.search(
        r"\bto\s+([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,})",
        text,
        re.IGNORECASE,
    )
    if not recipient:
        raise InvalidRequest("Who should receive the email? Please give an address.")
    rest = text[recipient.end():]

    message = re.search(
        r"\b(?:and\s+)?(?:with\s+)?(?:message|body|saying|that says)\b\s*:?\s*(.+)$",
        rest,
        re.IGNORECASE | re.DOTALL,
    )
    if not message:
        raise InvalidRequest(
            "What should the email say? For example: "
            "'... saying the demo has moved to Friday'."
        )
    body = message.group(1).strip()

    subject = re.search(
        r"\bsubject\b\s*:?\s*(.+)$", rest[: message.start()], re.IGNORECASE | re.DOTALL
    )
    title = subject.group(1).strip(" \t\r\n:;,-") if subject else ""
    if not title:
        first_line = body.splitlines()[0].rstrip(".?!")
        title = first_line if len(first_line) <= 80 else first_line[:77].rstrip() + "..."
    return {"to": recipient.group(1), "subject": " ".join(title.split()), "body": body}


def describe_action(action: Dict[str, Any]) -> str:
    """What exactly will happen, for the approval message."""
    kind = action["type"]
    if kind == "create_jira_issue":
        return (
            f"Create a Jira issue in {action['project_key']} "
            f"titled \"{action['summary']}\"."
        )
    if kind == "update_jira_issue":
        return (
            f"Change the {action['field']} of {action['issue_key']} "
            f"to \"{action['value']}\"."
        )
    return (
        f"Send an email to {action['to']} with the subject "
        f"\"{action['subject']}\" and this message:\n\n{action['body']}"
    )


# =========================================================
# EXECUTION
# =========================================================


def execute_action(state: AgentState) -> AgentState:
    """Run the proposed action. Refuses unless the user approved it."""
    action = state.get("requested_action")
    if not action:
        return {**state, "action_result": None}
    if state.get("approved") is not True:
        return {
            **state,
            "action_result": {
                "success": False,
                "status": "approval_required",
                "message": "This action needs your approval first.",
            },
        }

    try:
        result = _run(action)
    except Exception as error:
        return {
            **state,
            "action_result": {
                "success": False,
                "status": "error",
                "message": str(error),
            },
            "error": str(error),
        }
    return {**state, "action_result": result, "error": None}


def _run(action: Dict[str, Any]) -> Dict[str, Any]:
    kind = action["type"]

    if kind == "create_jira_issue":
        return create_jira_issue(
            project_key=action["project_key"],
            summary=action["summary"],
            description=action["description"],
        )

    if kind == "send_email":
        return send_email(
            to=action["to"], subject=action["subject"], body=action["body"]
        )

    if kind == "update_jira_issue":
        issue_key, value = action["issue_key"], action["value"]
        if action["field"] == "summary":
            return update_jira_issue(issue_key=issue_key, fields={"summary": value})

        transitions = get_jira_issue_transitions(issue_key)
        names = {item["to"]["name"].lower(): item for item in transitions}
        if value.lower() not in names:
            available = ", ".join(item["to"]["name"] for item in transitions)
            raise InvalidRequest(
                f"{issue_key} cannot move to \"{value}\". Possible: {available}."
            )
        return transition_jira_issue(
            issue_key=issue_key, transition_id=names[value.lower()]["id"]
        )

    raise InvalidRequest(f"Unknown action: {kind}")
