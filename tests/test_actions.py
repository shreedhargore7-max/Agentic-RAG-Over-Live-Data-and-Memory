"""Proposals, approval and execution of Jira and Gmail actions."""

import pytest

from app.agent import action_agent
from app.agent.action_agent import build_action
from app.agent.graph import NoPendingAction, resolve_action, run_agent


@pytest.fixture
def outbox(monkeypatch):
    """Records what would be sent to Jira and Gmail."""
    sent = []

    def record(kind):
        def send(**fields):
            sent.append((kind, fields))
            return {"success": True, "message": f"{kind} done"}

        return send

    monkeypatch.setattr(action_agent, "create_jira_issue", record("create"))
    monkeypatch.setattr(action_agent, "update_jira_issue", record("update"))
    monkeypatch.setattr(action_agent, "transition_jira_issue", record("move"))
    monkeypatch.setattr(action_agent, "send_email", record("email"))
    return sent


@pytest.mark.parametrize(
    "query, title",
    [
        ("Create a Jira task to design the payment page", "Design the payment page"),
        ("Create a Jira task for the database connection issue", "Database connection issue"),
        ("please add a task: write release notes", "Write release notes"),
        ("Raise a ticket titled Login fails on Safari", "Login fails on Safari"),
    ],
)
def test_new_issue_gets_its_title_from_the_request(query, title):
    assert build_action(query)["summary"] == title


def test_new_issue_description():
    action = build_action("Create a task Fix login description: Fails on Safari 18")
    assert action["summary"] == "Fix login"
    assert action["description"] == "Fails on Safari 18"


@pytest.mark.parametrize(
    "query",
    [
        "Send an email to a@example.com subject: Update message: We are on track.",
        "Send an email to a@example.com with subject Update and message We are on track.",
    ],
)
def test_email_formats(query):
    assert build_action(query) == {
        "type": "send_email",
        "to": "a@example.com",
        "subject": "Update",
        "body": "We are on track.",
    }


@pytest.mark.parametrize(
    "query, field, value",
    [
        ("Update Jira issue KAN-10 status to Done", "status", "Done"),
        ("Move kan-10 to In Progress", "status", "In Progress"),
        ("Change KAN-10 summary to New title", "summary", "New title"),
    ],
)
def test_issue_updates(query, field, value):
    action = build_action(query)
    assert (action["issue_key"], action["field"], action["value"]) == (
        "KAN-10",
        field,
        value,
    )


@pytest.mark.parametrize(
    "question",
    [
        "Who asked us to create a task for the login page?",
        "What changed in the Jira issue KAN-2?",
        "Did Ravi send an email about the database?",
    ],
)
def test_questions_are_not_actions(question):
    assert build_action(question) is None


@pytest.mark.parametrize(
    "query, hint",
    [
        ("Create a Jira task", "What should the task be called"),
        ("Send an email saying hello", "Who should receive"),
        ("Send an email to a@example.com", "What should the email say"),
        ("Update the Jira issue status to Done", "Which issue"),
    ],
)
def test_incomplete_request_asks_for_what_is_missing(query, hint, outbox):
    result = run_agent(query)
    assert hint in result["answer"]
    assert "action_id" not in result
    assert outbox == []


def test_nothing_is_sent_before_approval(outbox):
    result = run_agent("Send an email to a@example.com saying the demo moved")
    assert result["requires_approval"] is True
    assert "a@example.com" in result["answer"]
    assert "the demo moved" in result["answer"]
    assert outbox == []


def test_approval_sends_exactly_what_was_shown(outbox):
    proposal = run_agent("Create a Jira task to design the payment page")
    shown = proposal["requested_action"]
    resolve_action(proposal["action_id"], approved=True)
    assert outbox == [
        ("create", {key: shown[key] for key in ("project_key", "summary", "description")})
    ]


def test_rejection_sends_nothing(outbox):
    proposal = run_agent("Create a Jira task to design the payment page")
    result = resolve_action(proposal["action_id"], approved=False)
    assert "Nothing was changed" in result["answer"]
    assert outbox == []


def test_an_approval_works_only_once(outbox):
    proposal = run_agent("Create a Jira task to design the payment page")
    resolve_action(proposal["action_id"], approved=True)
    with pytest.raises(NoPendingAction):
        resolve_action(proposal["action_id"], approved=True)
    assert len(outbox) == 1


def test_failure_is_reported(monkeypatch):
    def refuse(**fields):
        raise RuntimeError("Jira API error 401")

    monkeypatch.setattr(action_agent, "create_jira_issue", refuse)
    proposal = run_agent("Create a Jira task to design the payment page")
    result = resolve_action(proposal["action_id"], approved=True)
    assert result["answer"] == "The action failed: Jira API error 401"


def test_unknown_status_lists_the_possible_ones(outbox):
    proposal = run_agent("Move KAN-2 to Cancelled")
    result = resolve_action(proposal["action_id"], approved=True)
    assert "Possible: To Do, In Progress, Done" in result["answer"]
    assert outbox == []
