"""HTTP API and web page. Run with: uvicorn app.api.server:app"""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from app.agent.graph import NoPendingAction, resolve_action, run_agent
from app.config import is_demo_mode
from app.models.schemas import ActionDecision, AgentRequest, AgentResponse

INDEX_PAGE = Path(__file__).resolve().parents[1] / "frontend" / "index.html"

app = FastAPI(
    title="Project Assistant API",
    description="Answers project questions from Jira, Gmail, Notion and documents.",
    version="1.1.0",
)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(INDEX_PAGE)


@app.get("/health")
def health():
    return {"status": "healthy", "demo_mode": is_demo_mode()}


@app.post("/run", response_model=AgentResponse)
def run(request: AgentRequest):
    """Answer a question, or propose an action and return its `action_id`."""
    try:
        return run_agent(request.user_query, request.project_name)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/actions/{action_id}", response_model=AgentResponse)
def decide(action_id: str, decision: ActionDecision):
    """Approve or reject a proposed action. Works once per action."""
    try:
        return resolve_action(action_id, decision.approved)
    except NoPendingAction as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
