# Agentic RAG Over Live Data and Memory

[![tests](https://github.com/shreedhargore7-max/Agentic-RAG-Over-Live-Data-and-Memory/actions/workflows/tests.yml/badge.svg)](https://github.com/shreedhargore7-max/Agentic-RAG-Over-Live-Data-and-Memory/actions/workflows/tests.yml)

A project assistant built with LangGraph. Ask a question and it reads Jira,
Gmail, Notion and your project PDF, then answers **with a source for each
fact**. It can also create Jira issues and send emails, but **only after you
approve the exact action**.

![An answer with its sources](docs/answer.png)

![The assistant waits for approval before creating a Jira issue](docs/approval.png)

## Try it in two minutes (no accounts needed)

Needs Python 3.11 or newer.

```bash
git clone https://github.com/shreedhargore7-max/Agentic-RAG-Over-Live-Data-and-Memory.git
cd Agentic-RAG-Over-Live-Data-and-Memory
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.api.server:app
```

Open <http://127.0.0.1:8000>. Without accounts it runs in demo mode on sample
data. Try:

1. `What are the blockers in Project X?`
2. `What are the deadlines?`
3. `Create a Jira task to add password reset`, then approve or reject it

The first document search downloads a small embedding model (about 90 MB).

For a chat screen, keep the API running and start this in a second terminal:

```bash
streamlit run app/ui/streamlit_app.py
```

## How it works

```mermaid
flowchart TD
    Q[Request] --> G{Input guardrail}
    G -->|unsafe or off topic| X[Stop with a reason]
    G --> T{Question or action?}

    T -->|action| P[Propose the exact action]
    P --> H{Pause: human approves?}
    H -->|yes| E[Run in Jira or Gmail]
    H -->|no| C[Cancel]

    T -->|question| D[Split into sub-questions]
    D --> L[Plan: which sources?]
    L --> S[Read Jira, Gmail, Notion and PDF]
    S --> R[Remove duplicates and personal data]
    R --> A[LLM answers from the evidence]
    A --> V{Citations and claims valid?}
    V -->|yes| O[Answer with sources]
    V -->|no| F[Plain list of the evidence] --> O
```

Design decisions:

- **Approve exactly what runs.** The workflow pauses with LangGraph's
  `interrupt` and continues from the saved state, so the text you approved is
  the text that is sent. Each approval works once. A request cannot approve
  itself.
- **Personal data stays out of the model.** Emails, phone numbers, IP addresses
  and API keys are removed from the evidence before the LLM sees it, and the API
  never returns the original.
- **Invented sources are caught.** Every `[JIRA: KAN-2]` in an answer must match
  something that was really retrieved. If not, the answer is replaced with a
  plain list of the evidence.
- **It keeps working when parts fail.** If a source is down, the answer uses the
  others and names the one it could not read. If the LLM is down, you still get
  the matching evidence.

## Connect your own accounts

```bash
cp .env.example .env             # Windows: copy .env.example .env
```

Set `DEMO_MODE=false` and fill in the sources you want. Each one is optional.

| Source | What you need |
| --- | --- |
| LLM | `OPENROUTER_API_KEY` |
| Jira | `JIRA_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY` |
| Notion | `NOTION_TOKEN`, with the project page shared with the integration |
| Gmail | `credentials.json`, see below |
| Your PDF | `python -m app.rag.ingest path/to/file.pdf` |

**Gmail:** in the Google Cloud console, enable the Gmail API, create an OAuth
client of type "Desktop app", and save the download as `credentials.json` in
this folder. A browser window asks for permission on first use. Git ignores
`credentials.json` and the `token.json` it creates.

## API

| Call | Purpose |
| --- | --- |
| `POST /run` `{"user_query": "..."}` | Answers, or proposes an action and returns its `action_id` |
| `POST /actions/{action_id}` `{"approved": true}` | Approves or rejects that action |
| `GET /health` | Status, and whether demo mode is on |

Interactive documentation is at <http://127.0.0.1:8000/docs>.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest              # offline, no keys needed
python -m pytest -m live      # reads your real accounts, never writes
```

The offline tests run the whole workflow, the API and the Streamlit screen with
the demo data. The language model and the embedding model are replaced, so they
check the system around the models, not the quality of a model's answers.

## Project layout

```text
app/
  agent/       LangGraph workflow, planner, answer and action agents
  api/         FastAPI server
  frontend/    web page served by the API
  ui/          Streamlit chat
  guardrails/  input check, personal data removal, citation and claim checks
  rag/         PDF indexing and search with ChromaDB
  tools/       Jira, Gmail, Notion and the demo data
data/          sample PDF and demo records
tests/
```

## Limits

- The API has no login. Run it on your own computer, not on the open internet.
- Waiting approvals are kept in memory, so restarting the server cancels them.
- Citation checks prove that a source exists. They do not prove that the model
  read it correctly.
- One Jira project at a time.
