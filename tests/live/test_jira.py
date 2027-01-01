"""Needs a configured .env. Only reads, never writes."""

import pytest

from app.config import jira_project_key
from app.tools.jira import (
    get_project,
    get_project_issues,
)

pytestmark = pytest.mark.live


def test_jira_connection():
    project = get_project(jira_project_key())

    assert project is not None
    assert project.get("key") == jira_project_key()


def test_jira_project_issues():
    issues = get_project_issues(jira_project_key())

    assert isinstance(issues, list)

    for issue in issues:
        assert "key" in issue
        assert "summary" in issue
        assert "status" in issue