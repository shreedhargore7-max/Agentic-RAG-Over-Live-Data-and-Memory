"""The agent as a LangGraph workflow.

Questions:  guardrail -> decompose -> plan -> collect evidence -> redact
            -> answer -> validate -> (fallback answer if validation failed)
Actions:    guardrail -> propose -> pause for approval -> execute or cancel
"""

import threading
import uuid
from typing import Any, Dict, Literal

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.agent.action_agent import describe_action, detect_action, execute_action
from app.agent.answer_agent import answer_agent, fallback_answer_agent
from app.agent.decomposer import decompose_query
from app.agent.evidence import aggregate_evidence
from app.agent.executor import execute_plan
from app.agent.planner import create_plan
from app.agent.state import AgentState
from app.guardrails.citation_validator import validate_citations
from app.guardrails.input_guardrail import input_guardrail
from app.guardrails.output_validator import validate_output
from app.guardrails.pii_redactor import redact_evidence

DEFAULT_PROJECT = "Project X"


class NoPendingAction(LookupError):
    """The action was already answered, or never existed."""


# =========================================================
# NODES: INPUT
# =========================================================


def input_guardrail_node(state: AgentState) -> AgentState:
    result = input_guardrail(state.get("user_query", ""))
    if result["allowed"]:
        return {"intent": "project_analysis", "error": None}
    return {"intent": "blocked", "answer": result["reason"], "error": result["reason"]}


def route_input(state: AgentState) -> Literal["continue", "stop"]:
    return "stop" if state.get("error") else "continue"


def route_request(state: AgentState) -> Literal["action", "question", "stop"]:
    if state.get("error"):
        return "stop"
    return "action" if state.get("requested_action") else "question"


# =========================================================
# NODES: ACTIONS
# =========================================================


def approval_node(state: AgentState) -> AgentState:
    """Pause the workflow until a person answers.

    LangGraph saves the state here. The run continues from this line with the
    person's answer, so what is executed is exactly what was shown.
    """
    approved = interrupt(state["requested_action"])
    return {"approved": approved is True, "requires_approval": False}


def route_approval(state: AgentState) -> Literal["execute", "cancel"]:
    return "execute" if state.get("approved") is True else "cancel"


def action_result_node(state: AgentState) -> AgentState:
    result = state.get("action_result") or {}
    if result.get("success"):
        return {"answer": result["message"]}
    return {"answer": f"The action failed: {result.get('message', 'unknown error')}"}


def cancel_node(state: AgentState) -> AgentState:
    return {"answer": "Cancelled. Nothing was changed.", "action_result": None}


# =========================================================
# NODES: QUESTIONS
# =========================================================


def decomposer_node(state: AgentState) -> AgentState:
    result = decompose_query(state["user_query"])
    return {
        "intent": result["intent"],
        "project_name": result["project_name"] or state["project_name"],
        "sub_questions": result["sub_questions"],
    }


def planner_node(state: AgentState) -> AgentState:
    return create_plan(state["project_name"], state["sub_questions"])


def pii_redactor_node(state: AgentState) -> AgentState:
    return {"redacted_evidence": redact_evidence(state.get("evidence", []))}


def validation_node(state: AgentState) -> AgentState:
    answer, evidence = state["answer"], state.get("redacted_evidence", [])
    citations = validate_citations(answer, evidence)
    output = validate_output(answer, evidence)
    return {
        "citations": citations["citations"],
        "citation_validation_passed": citations["passed"],
        "output_validation_passed": output["passed"],
        "validation_errors": state.get("validation_errors", [])
        + citations["errors"]
        + output["errors"],
    }


def route_validation(state: AgentState) -> Literal["done", "fallback"]:
    """Replace a model answer that failed validation, once."""
    passed = state["citation_validation_passed"] and state["output_validation_passed"]
    return "done" if passed or state.get("used_fallback") else "fallback"


# =========================================================
# GRAPH
# =========================================================


def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("input_guardrail", input_guardrail_node)
    graph.add_node("action_detection", detect_action)
    graph.add_node("approval", approval_node)
    graph.add_node("execute_action", execute_action)
    graph.add_node("action_result", action_result_node)
    graph.add_node("cancel", cancel_node)
    graph.add_node("decomposer", decomposer_node)
    graph.add_node("planner", planner_node)
    graph.add_node("executor", execute_plan)
    graph.add_node("evidence_aggregator", aggregate_evidence)
    graph.add_node("pii_redactor", pii_redactor_node)
    graph.add_node("answer_agent", answer_agent)
    graph.add_node("validation", validation_node)
    graph.add_node("fallback_answer", fallback_answer_agent)

    graph.add_edge(START, "input_guardrail")
    graph.add_conditional_edges(
        "input_guardrail", route_input, {"continue": "action_detection", "stop": END}
    )
    graph.add_conditional_edges(
        "action_detection",
        route_request,
        {"action": "approval", "question": "decomposer", "stop": END},
    )

    graph.add_conditional_edges(
        "approval", route_approval, {"execute": "execute_action", "cancel": "cancel"}
    )
    graph.add_edge("execute_action", "action_result")
    graph.add_edge("action_result", END)
    graph.add_edge("cancel", END)

    graph.add_edge("decomposer", "planner")
    graph.add_edge("planner", "executor")
    graph.add_edge("executor", "evidence_aggregator")
    graph.add_edge("evidence_aggregator", "pii_redactor")
    graph.add_edge("pii_redactor", "answer_agent")
    graph.add_edge("answer_agent", "validation")
    graph.add_conditional_edges(
        "validation", route_validation, {"done": END, "fallback": "fallback_answer"}
    )
    graph.add_edge("fallback_answer", "validation")

    return graph.compile(checkpointer=InMemorySaver())


# =========================================================
# ENTRY POINTS
# =========================================================

_graph = build_graph()
_pending: set[str] = set()
_lock = threading.Lock()


def _config(action_id: str) -> Dict[str, Any]:
    return {"configurable": {"thread_id": action_id}}


def run_agent(user_query: str, project_name: str = DEFAULT_PROJECT) -> Dict[str, Any]:
    """Answer a question, or propose an action.

    An action is never executed here. The result has `requires_approval` and
    an `action_id` to pass to `resolve_action`.
    """
    if not user_query or not user_query.strip():
        raise ValueError("User query cannot be empty.")

    action_id = uuid.uuid4().hex
    result = _graph.invoke(
        {
            "user_query": user_query.strip(),
            "project_name": (project_name or "").strip() or DEFAULT_PROJECT,
            "validation_errors": [],
            "source_errors": [],
        },
        _config(action_id),
    )

    if result.pop("__interrupt__", None):
        with _lock:
            _pending.add(action_id)
        return {
            **result,
            "action_id": action_id,
            "answer": (
                "Approval needed: "
                + describe_action(result["requested_action"])
            ),
        }

    _graph.checkpointer.delete_thread(action_id)
    return result


def resolve_action(action_id: str, approved: bool) -> Dict[str, Any]:
    """Execute or cancel a proposed action. Each proposal works only once."""
    with _lock:
        if action_id not in _pending:
            raise NoPendingAction("This action was already answered or has expired.")
        _pending.remove(action_id)

    result = _graph.invoke(Command(resume=approved is True), _config(action_id))
    _graph.checkpointer.delete_thread(action_id)
    return result
