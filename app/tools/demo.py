"""Stand-in for Jira, Gmail and Notion, so the app runs without accounts."""

import json

from app.config import PROJECT_ROOT, jira_project_key

DEMO_FILE = PROJECT_ROOT / "data" / "demo.json"


def demo_records(source: str) -> list[dict]:
    return json.loads(DEMO_FILE.read_text(encoding="utf-8"))[source]


def simulated(message: str, **details) -> dict:
    return {
        "success": True,
        "status": "simulated",
        "message": f"Demo mode: {message} Nothing was sent.",
        **details,
    }


DEMO_TRANSITIONS = [
    {"id": "11", "to": {"name": "To Do"}},
    {"id": "21", "to": {"name": "In Progress"}},
    {"id": "31", "to": {"name": "Done"}},
]


def demo_issue_key() -> str:
    return f"{jira_project_key()}-5"
