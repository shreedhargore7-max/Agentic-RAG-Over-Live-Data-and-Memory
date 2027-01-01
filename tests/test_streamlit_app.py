"""Clicks through the real Streamlit screen, connected to the real API."""

from pathlib import Path

import pytest
import requests
from fastapi.testclient import TestClient
from streamlit.testing.v1 import AppTest

from app.agent import action_agent
from app.api.server import app as api

SCREEN = Path(__file__).resolve().parents[1] / "app" / "ui" / "streamlit_app.py"


@pytest.fixture
def sent(monkeypatch):
    calls = []

    def create(**fields):
        calls.append(fields["summary"])
        return {"success": True, "message": "Created KAN-5"}

    monkeypatch.setattr(action_agent, "create_jira_issue", create)
    return calls


@pytest.fixture
def screen(monkeypatch):
    client = TestClient(api)

    def request(method, url, json=None, timeout=None):
        response = client.request(
            method, url.removeprefix("http://127.0.0.1:8000"), json=json
        )
        response.ok = response.is_success
        return response

    monkeypatch.setattr(requests, "request", request)
    return AppTest.from_file(str(SCREEN), default_timeout=60).run()


def click(screen, label):
    next(button for button in screen.button if label in button.label).click().run()
    assert not screen.exception


def ask(screen, text):
    screen.chat_input[0].set_value(text).run()
    assert not screen.exception


def last_answer(screen):
    return screen.session_state.messages[-1]["content"]


def test_question(screen):
    ask(screen, "What are the blockers in Project X?")
    assert "KAN-2" in last_answer(screen)


def test_approve_button_runs_the_action(screen, sent):
    ask(screen, "Create a Jira task to add password reset")
    assert sent == []
    click(screen, "Approve")
    assert sent == ["Add password reset"]
    assert last_answer(screen) == "Created KAN-5"
    assert not any("Approve" in button.label for button in screen.button)


def test_reject_button_runs_nothing(screen, sent):
    ask(screen, "Create a Jira task to add password reset")
    click(screen, "Reject")
    assert sent == []
    assert "Nothing was changed" in last_answer(screen)
