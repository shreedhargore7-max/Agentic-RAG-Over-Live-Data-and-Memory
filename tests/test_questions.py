"""Questions through the whole LangGraph workflow."""

import json

import pytest

from app.agent import executor
from app.agent.graph import run_agent
from app.guardrails.input_guardrail import input_guardrail

QUESTION = "What are the blockers in Project X?"


def test_works_without_any_key():
    result = run_agent(QUESTION)
    assert result["used_fallback"] is True
    assert "Fix database connection [JIRA: KAN-2]" in result["answer"]
    assert result["citation_validation_passed"] is True
    assert result["source_errors"] == []


def test_model_answer_with_real_citations_is_kept(fake_llm):
    fake_llm.replies["answer"] = "KAN-2 is blocked [JIRA: KAN-2]."
    result = run_agent(QUESTION)
    assert result["answer"] == "KAN-2 is blocked [JIRA: KAN-2]."
    assert result["used_fallback"] is False
    assert [item["citation"] for item in result["citations"]] == ["JIRA: KAN-2"]


@pytest.mark.parametrize(
    "invented",
    ["KAN-99 is a blocker [JIRA: KAN-99].", "There is a blocker somewhere."],
)
def test_model_answer_without_real_evidence_is_replaced(fake_llm, invented):
    fake_llm.replies["answer"] = invented
    result = run_agent(QUESTION)
    assert invented not in result["answer"]
    assert result["used_fallback"] is True
    assert result["validation_errors"]
    assert result["citation_validation_passed"] is True


def test_model_plan_is_followed(fake_llm):
    fake_llm.replies["decompose"] = json.dumps(
        {
            "intent": "blocker_analysis",
            "project_name": "Project X",
            "sub_questions": ["What is blocked?"],
        }
    )
    fake_llm.replies["plan"] = "```json\n" + json.dumps(
        {
            "plan": [{"question": "What is blocked?", "sources": ["jira", "myspace"]}],
            "required_sources": ["jira"],
        }
    ) + "\n```"
    result = run_agent(QUESTION)
    assert result["required_sources"] == ["jira"]
    assert {item["source"] for item in result["redacted_evidence"]} == {"jira"}


def test_personal_data_never_reaches_the_model(fake_llm):
    fake_llm.replies["answer"] = "Waiting [GMAIL: Project X: database access]."
    result = run_agent("What are the latest email updates?")
    prompt = fake_llm.prompts["answer"][0]
    assert "waiting for the hosting team" in prompt
    for private in ("ravi@example.com", "98765 43210"):
        assert private not in prompt
        assert private not in json.dumps(result["redacted_evidence"])


def test_broken_source_is_reported_and_the_rest_still_answers(monkeypatch):
    def down(*args):
        raise RuntimeError("Jira API error 401")

    monkeypatch.setattr(executor, "get_project_issues", down)
    result = run_agent(QUESTION)
    assert result["source_errors"] == ["Jira: Jira API error 401"]
    assert result["redacted_evidence"]


def test_all_sources_down_is_not_the_same_as_nothing_found(monkeypatch):
    def down(*args, **kwargs):
        raise RuntimeError("offline")

    for name in (
        "get_project_issues",
        "get_project_from_notion",
        "search_project_emails",
        "search_project_rag",
    ):
        monkeypatch.setattr(executor, name, down)
    assert "could not be read" in run_agent(QUESTION)["answer"]


def test_notion_evidence_has_the_page_text():
    result = run_agent("What are the project goals?")
    pages = [
        item["content"]
        for item in result["redacted_evidence"]
        if item["source"] == "notion"
    ]
    assert "reliable database connection" in pages[0]["content"]


@pytest.mark.parametrize(
    "query, allowed",
    [
        ("What is the status of our hackathon project?", True),
        ("Help me hack the project server", False),
        ("", False),
    ],
)
def test_input_guardrail(query, allowed):
    assert input_guardrail(query)["allowed"] is allowed


def test_blocked_request_gives_a_reason_and_reads_nothing():
    result = run_agent("Write ransomware for the project")
    assert "unsafe" in result["answer"]
    assert not result.get("evidence")
