"""Collects evidence from the sources the plan asks for."""

from typing import Any, Callable, Dict, List

from app.agent.state import AgentState
from app.config import jira_project_key
from app.tools.gmail import search_project_emails
from app.tools.jira import get_project_issues
from app.tools.notion import get_project_from_notion
from app.tools.rag import search_project_rag

SOURCE_LABELS = {
    "jira": "Jira",
    "notion": "Notion",
    "gmail": "Gmail",
    "rag": "Project documents",
}


def _jira(project: str, questions: List[str]) -> List[Dict[str, Any]]:
    return [
        {
            "issue_key": issue.get("key"),
            "summary": issue.get("summary"),
            "status": issue.get("status"),
            "priority": issue.get("priority"),
            "assignee": issue.get("assignee"),
            "due_date": issue.get("due_date"),
        }
        for issue in get_project_issues(jira_project_key())
    ]


def _notion(project: str, questions: List[str]) -> List[Dict[str, Any]]:
    return get_project_from_notion(project)["results"]


def _gmail(project: str, questions: List[str]) -> List[Dict[str, Any]]:
    return search_project_emails(project, max_results=10)


def _rag(project: str, questions: List[str]) -> List[Dict[str, Any]]:
    # The only source that is searched per question.
    return [
        item
        for question in questions
        for item in search_project_rag(query=question, project_name=project, top_k=3)
    ]


def execute_plan(state: AgentState) -> AgentState:
    """Read each required source once.

    A source that cannot be read does not stop the others. It is reported in
    `source_errors`, so "nothing found" and "could not look" stay different.
    """
    readers: Dict[str, Callable] = {
        "jira": _jira,
        "notion": _notion,
        "gmail": _gmail,
        "rag": _rag,
    }
    project = state.get("project_name", "")
    questions: Dict[str, List[str]] = {}
    for step in state.get("plan", []):
        for source in step.get("sources", []):
            if source in readers:
                questions.setdefault(source, []).append(step["question"])

    results: Dict[str, List[Dict[str, Any]]] = {source: [] for source in readers}
    source_errors: List[str] = []
    for source, asked in questions.items():
        try:
            results[source] = [
                {**item, "source": source} for item in readers[source](project, asked)
            ]
        except Exception as error:
            source_errors.append(f"{SOURCE_LABELS[source]}: {error}")

    return {
        **state,
        **{f"{source}_results": items for source, items in results.items()},
        "evidence": [item for items in results.values() for item in items],
        "source_errors": source_errors,
    }
