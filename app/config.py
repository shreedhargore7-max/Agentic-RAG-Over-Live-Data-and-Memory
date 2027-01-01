"""Settings, read from `.env`. Nothing here raises at import time."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")


class ConfigurationError(RuntimeError):
    """A setting needed for the requested operation is missing."""


def get_env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def require_env(name: str) -> str:
    value = get_env(name)
    if not value:
        raise ConfigurationError(
            f"{name} is not set. Add it to the .env file (see .env.example)."
        )
    return value


def gmail_credentials_file() -> Path:
    return PROJECT_ROOT / "credentials.json"


def is_demo_mode() -> bool:
    """Whether Jira, Gmail and Notion are replaced by the bundled demo data.

    DEMO_MODE decides when it is set. Otherwise demo mode is on until at least
    one of the three is configured.
    """
    flag = get_env("DEMO_MODE").lower()
    if flag:
        return flag not in {"0", "false", "no", "off"}
    return not (
        get_env("JIRA_URL")
        or get_env("NOTION_TOKEN")
        or gmail_credentials_file().exists()
    )


def jira_project_key() -> str:
    return get_env("JIRA_PROJECT_KEY", "KAN")
