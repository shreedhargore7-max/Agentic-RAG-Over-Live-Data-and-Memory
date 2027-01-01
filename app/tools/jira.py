from typing import Any, Dict, List

import requests

from app.config import is_demo_mode, require_env
from app.tools.demo import (
    DEMO_TRANSITIONS,
    demo_issue_key,
    demo_records,
    simulated,
)


# =========================================================
# COMMON JIRA REQUEST
# =========================================================

def jira_request(
    method: str,
    endpoint: str,
    **kwargs: Any
) -> Dict[str, Any]:
    """
    Make an authenticated Jira API request.
    """

    url = f"{require_env('JIRA_URL').rstrip('/')}{endpoint}"

    response = requests.request(
        method=method,
        url=url,
        auth=(
            require_env("JIRA_EMAIL"),
            require_env("JIRA_API_TOKEN"),
        ),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
        timeout=30,
        **kwargs,
    )

    if not response.ok:
        raise RuntimeError(
            f"Jira API error {response.status_code}: "
            f"{response.text}"
        )

    # Some Jira endpoints may return an empty response.
    if not response.text.strip():
        return {}

    return response.json()


# =========================================================
# GET PROJECT
# =========================================================

def get_project(
    project_key: str
) -> Dict[str, Any]:
    """Get Jira project information."""

    if not project_key:
        raise ValueError(
            "Project key cannot be empty."
        )

    return jira_request(
        "GET",
        f"/rest/api/3/project/{project_key}"
    )


# =========================================================
# GET PROJECT ISSUES
# =========================================================

def get_project_issues(
    project_key: str,
    max_results: int = 20
) -> List[Dict[str, Any]]:
    """
    Retrieve issues belonging to a Jira project.
    """

    if not project_key:
        raise ValueError(
            "Project key cannot be empty."
        )

    if is_demo_mode():
        return demo_records("jira")[:max_results]

    jql = (
        f"project = {project_key} "
        f"ORDER BY updated DESC"
    )

    response = jira_request(
        "GET",
        "/rest/api/3/search/jql",
        params={
            "jql": jql,
            "maxResults": max_results,
            "fields": (
                "summary,status,priority,"
                "assignee,duedate,updated,"
                "description"
            ),
        },
    )

    issues = []

    for issue in response.get("issues", []):

        fields = issue.get(
            "fields",
            {}
        )

        status = fields.get(
            "status"
        )

        priority = fields.get(
            "priority"
        )

        assignee = fields.get(
            "assignee"
        )

        issues.append(
            {
                "key": issue.get("key"),

                "summary": fields.get(
                    "summary"
                ),

                "status": (
                    status.get("name")
                    if status
                    else None
                ),

                "priority": (
                    priority.get("name")
                    if priority
                    else None
                ),

                "assignee": (
                    assignee.get("displayName")
                    if assignee
                    else None
                ),

                "due_date": fields.get(
                    "duedate"
                ),

                "updated": fields.get(
                    "updated"
                ),

                "description": fields.get(
                    "description"
                ),
            }
        )

    return issues


# =========================================================
# SEARCH ISSUES
# =========================================================

def search_issues(
    jql: str,
    max_results: int = 20
) -> List[Dict[str, Any]]:
    """Search Jira using JQL."""

    if not jql or not jql.strip():
        raise ValueError(
            "JQL query cannot be empty."
        )

    response = jira_request(
        "GET",
        "/rest/api/3/search/jql",
        params={
            "jql": jql,
            "maxResults": max_results,
        },
    )

    return response.get(
        "issues",
        []
    )


# =========================================================
# CREATE JIRA ISSUE
# =========================================================

def create_issue(
    project_key: str,
    summary: str,
    description: str,
    issue_type: str = "Task",
) -> Dict[str, Any]:
    """
    Create a new Jira issue.

    This function performs a REAL Jira write operation.

    IMPORTANT:
    The caller (Action Agent) must ensure that the user
    has explicitly approved the action before calling this.
    """

    if not project_key:
        raise ValueError(
            "Project key cannot be empty."
        )

    if not summary or not summary.strip():
        raise ValueError(
            "Issue summary cannot be empty."
        )

    if not description or not description.strip():
        description = (
            "Issue created by MCPPROJECT agent."
        )

    payload = {
        "fields": {
            "project": {
                "key": project_key
            },

            "summary": summary.strip(),

            "description": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [
                            {
                                "type": "text",
                                "text": description.strip()
                            }
                        ]
                    }
                ]
            },

            "issuetype": {
                "name": issue_type
            },
        }
    }

    return jira_request(
        "POST",
        "/rest/api/3/issue",
        json=payload,
    )


# =========================================================
# UPDATE JIRA ISSUE
# =========================================================

def update_issue(
    issue_key: str,
    fields: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Update an existing Jira issue.
    """

    if not issue_key:
        raise ValueError(
            "Issue key cannot be empty."
        )

    if not isinstance(fields, dict):
        raise ValueError(
            "Fields must be provided as a dictionary."
        )

    if not fields:
        raise ValueError(
            "At least one field must be provided."
        )

    payload = {
        "fields": fields
    }

    return jira_request(
        "PUT",
        f"/rest/api/3/issue/{issue_key}",
        json=payload,
    )


# =========================================================
# UPDATE ISSUE SUMMARY
# =========================================================

def update_issue_summary(
    issue_key: str,
    summary: str
) -> Dict[str, Any]:
    """Update the summary of an existing Jira issue."""

    if not summary or not summary.strip():
        raise ValueError(
            "Issue summary cannot be empty."
        )

    return update_issue(
        issue_key,
        {
            "summary": summary.strip()
        }
    )


# =========================================================
# UPDATE ISSUE DESCRIPTION
# =========================================================

def update_issue_description(
    issue_key: str,
    description: str
) -> Dict[str, Any]:
    """Update the description of an existing Jira issue."""

    if not description or not description.strip():
        raise ValueError(
            "Issue description cannot be empty."
        )

    description_document = {
        "type": "doc",
        "version": 1,
        "content": [
            {
                "type": "paragraph",
                "content": [
                    {
                        "type": "text",
                        "text": description.strip()
                    }
                ]
            }
        ]
    }

    return update_issue(
        issue_key,
        {
            "description": description_document
        }
    )


# =========================================================
# GET ISSUE TRANSITIONS
# =========================================================

def get_issue_transitions(
    issue_key: str
) -> List[Dict[str, Any]]:
    """
    Get the available workflow transitions for a Jira issue.

    Example:
        KAN-10

    Returns a list containing transition IDs and names.
    """

    if not issue_key:
        raise ValueError(
            "Issue key cannot be empty."
        )

    response = jira_request(
        "GET",
        f"/rest/api/3/issue/{issue_key}/transitions",
    )

    return response.get(
        "transitions",
        []
    )


# =========================================================
# TRANSITION JIRA ISSUE
# =========================================================

def transition_issue(
    issue_key: str,
    transition_id: str
) -> Dict[str, Any]:
    """
    Move a Jira issue through its workflow.

    IMPORTANT:
    The caller (Action Agent) must ensure that the user
    has explicitly approved the action before calling this.
    """

    if not issue_key:
        raise ValueError(
            "Issue key cannot be empty."
        )

    if not transition_id:
        raise ValueError(
            "Transition ID cannot be empty."
        )

    payload = {
        "transition": {
            "id": str(transition_id)
        }
    }

    return jira_request(
        "POST",
        f"/rest/api/3/issue/{issue_key}/transitions",
        json=payload,
    )


# =========================================================
# WRITES USED BY THE ACTION AGENT
#
# The action agent calls these only after the user approved the exact action.
# =========================================================

def create_jira_issue(
    project_key: str,
    summary: str,
    description: str,
    issue_type: str = "Task",
) -> Dict[str, Any]:

    if is_demo_mode():
        return simulated(
            f'this would create "{summary}".', issue_key=demo_issue_key()
        )

    key = create_issue(project_key, summary, description, issue_type).get("key")
    return {
        "success": True,
        "status": "created",
        "issue_key": key,
        "message": f"Created {key}: {summary}",
    }


def update_jira_issue(
    issue_key: str,
    fields: Dict[str, Any],
) -> Dict[str, Any]:

    if is_demo_mode():
        return simulated(f"this would update {issue_key}.")

    update_issue(issue_key, fields)
    return {
        "success": True,
        "status": "updated",
        "issue_key": issue_key,
        "message": f"Updated {issue_key}.",
    }


def get_jira_issue_transitions(
    issue_key: str
) -> List[Dict[str, Any]]:

    if is_demo_mode():
        return DEMO_TRANSITIONS

    return get_issue_transitions(issue_key)


def transition_jira_issue(
    issue_key: str,
    transition_id: str
) -> Dict[str, Any]:

    if is_demo_mode():
        return simulated(f"this would move {issue_key}.")

    transition_issue(issue_key, transition_id)
    return {
        "success": True,
        "status": "updated",
        "issue_key": issue_key,
        "message": f"Moved {issue_key} to its new status.",
    }
