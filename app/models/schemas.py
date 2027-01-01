"""Request and response bodies of the API."""

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AgentRequest(BaseModel):
    user_query: str = Field(min_length=1, max_length=4000)
    project_name: str = Field(default="Project X", max_length=200)


class ActionDecision(BaseModel):
    approved: bool


class AgentResponse(BaseModel):
    """Only these fields leave the server.

    The raw evidence stays inside: it can hold personal data that was redacted
    from `redacted_evidence`.
    """

    answer: str = ""
    intent: Optional[str] = None
    project_name: Optional[str] = None
    sub_questions: List[str] = []
    required_sources: List[str] = []

    redacted_evidence: List[Dict[str, Any]] = []
    source_errors: List[str] = []
    citations: List[Dict[str, Any]] = []
    citation_validation_passed: Optional[bool] = None
    output_validation_passed: Optional[bool] = None
    validation_errors: List[str] = []
    used_fallback: bool = False

    requires_approval: bool = False
    action_id: Optional[str] = None
    requested_action: Optional[Dict[str, Any]] = None
    action_result: Optional[Dict[str, Any]] = None

    error: Optional[str] = None
