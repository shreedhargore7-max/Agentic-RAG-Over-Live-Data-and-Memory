"""The Jira and Notion clients, with the network layer replaced."""

import pytest

from app.agent.graph import run_agent
from app.config import is_demo_mode
from app.tools import jira, notion


class Response:
    def __init__(self, data, ok=True, status_code=200):
        self._data, self.ok, self.status_code = data, ok, status_code
        self.text = str(data) if data else ""

    def json(self):
        return self._data


@pytest.fixture
def live(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setenv("JIRA_URL", "https://team.example.com/")
    monkeypatch.setenv("JIRA_EMAIL", "me@example.com")
    monkeypatch.setenv("JIRA_API_TOKEN", "placeholder")


def test_demo_mode_turns_off_when_a_source_is_configured(monkeypatch):
    monkeypatch.delenv("DEMO_MODE")
    assert is_demo_mode() is True
    monkeypatch.setenv("JIRA_URL", "https://team.example.com")
    assert is_demo_mode() is False


def test_create_issue_request(live, monkeypatch):
    sent = {}

    def request(**kwargs):
        sent.update(kwargs)
        return Response({"id": "1", "key": "WEB-7"})

    monkeypatch.setattr(jira.requests, "request", request)
    result = jira.create_jira_issue("WEB", "Add login", "With email")
    assert sent["url"] == "https://team.example.com/rest/api/3/issue"
    assert sent["json"]["fields"]["project"] == {"key": "WEB"}
    assert sent["json"]["fields"]["summary"] == "Add login"
    assert result["message"] == "Created WEB-7: Add login"


def test_jira_error_is_raised(live, monkeypatch):
    monkeypatch.setattr(
        jira.requests, "request", lambda **_: Response("denied", False, 401)
    )
    with pytest.raises(RuntimeError, match="401"):
        jira.get_project_issues("WEB")


def test_notion_reads_page_text(live, monkeypatch):
    class Children:
        def list(self, block_id, **_):
            text = [{"plain_text": f"Text of {block_id}"}]
            return {
                "results": [{"type": "paragraph", "paragraph": {"rich_text": text}}],
                "has_more": False,
            }

    class FakeClient:
        blocks = type("Blocks", (), {"children": Children()})()

        def search(self, query):
            title = {"type": "title", "title": [{"plain_text": "Plan"}]}
            return {
                "results": [
                    {"object": "page", "id": "p1", "url": "u", "properties": {"T": title}}
                ]
            }

    monkeypatch.setattr(notion, "get_client", lambda: FakeClient())
    page = notion.get_project_from_notion("Project X")["results"][0]
    assert (page["title"], page["content"]) == ("Plan", "Text of p1")


def test_missing_settings_are_explained_not_fatal(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    result = run_agent("Give me a full project overview")
    problems = " ".join(result["source_errors"])
    assert "JIRA_URL is not set" in problems
    assert "NOTION_TOKEN is not set" in problems
    assert "credentials.json" in problems
