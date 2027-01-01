import json

from fastapi.testclient import TestClient

from app.api.server import app

client = TestClient(app)


def post(path, **body):
    return client.post(path, json=body)


def test_page_and_health():
    assert "Project Assistant" in client.get("/").text
    assert client.get("/health").json() == {"status": "healthy", "demo_mode": True}


def test_question_returns_no_raw_evidence():
    body = post("/run", user_query="What are the latest email updates?").json()
    assert body["redacted_evidence"]
    assert "evidence" not in body and "gmail_results" not in body
    assert "ravi@example.com" not in json.dumps(body)


def test_approval_flow():
    proposal = post("/run", user_query="Create a task to add password reset").json()
    assert proposal["requires_approval"] is True
    path = f"/actions/{proposal['action_id']}"
    assert "Add password reset" in post(path, approved=True).json()["answer"]
    assert post(path, approved=True).status_code == 409


def test_approval_cannot_be_sent_with_the_request():
    body = post("/run", user_query="Create a task to add login", approved=True).json()
    assert body["requires_approval"] is True
    assert body["action_result"] is None


def test_bad_requests():
    assert post("/run", user_query="").status_code == 422
    assert post("/run", user_query="   ").status_code == 400
    assert post("/actions/unknown", approved=True).status_code == 409
