"""Keep the test suite offline: no keys, no network, no shared database."""

import hashlib
import socket

import numpy as np
import pytest

from app.agent import llm
from app.rag import ingest, rag_tool, vectorstore
from app.tools import notion

KEYS = (
    "OPENROUTER_API_KEY",
    "NOTION_TOKEN",
    "JIRA_URL",
    "JIRA_EMAIL",
    "JIRA_API_TOKEN",
    "JIRA_PROJECT_KEY",
    "DEMO_MODE",
)


def word_vectors(texts):
    """A tiny stand-in for the embedding model: texts sharing words are close."""
    vectors = np.zeros((len(texts), 256), dtype=np.float32)
    for row, text in enumerate(texts):
        for word in text.lower().replace(".", " ").replace("?", " ").split():
            vectors[row, int(hashlib.md5(word.encode()).hexdigest(), 16) % 256] += 1
    return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1)


@pytest.fixture(autouse=True)
def offline(request, monkeypatch, tmp_path):
    if "live" in request.keywords:
        return

    for name in KEYS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setattr(llm, "_client", None)
    notion.get_client.cache_clear()

    monkeypatch.setattr(vectorstore, "CHROMA_PATH", tmp_path / "chroma")
    monkeypatch.setattr(ingest, "create_embeddings", word_vectors)
    monkeypatch.setattr(
        rag_tool, "create_query_embedding", lambda text: word_vectors([text])[0]
    )

    real_connect = socket.socket.connect

    def local_only(self, address):
        if isinstance(address, tuple) and address[0] not in {"127.0.0.1", "::1"}:
            raise AssertionError(f"Test tried to reach the network: {address}")
        return real_connect(self, address)

    monkeypatch.setattr(socket.socket, "connect", local_only)


@pytest.fixture
def fake_llm(monkeypatch):
    """Make the model answer with set texts. Returns the prompts it received."""
    from app.agent import answer_agent, decomposer, planner

    prompts = {"answer": [], "decompose": [], "plan": []}
    replies = {"answer": "", "decompose": "", "plan": ""}

    def reply(kind):
        def ask(prompt):
            prompts[kind].append(prompt)
            if isinstance(replies[kind], Exception):
                raise replies[kind]
            return replies[kind]

        return ask

    monkeypatch.setattr(answer_agent, "ask_llm", reply("answer"))
    monkeypatch.setattr(decomposer, "ask_llm", reply("decompose"))
    monkeypatch.setattr(planner, "ask_llm", reply("plan"))
    return type("FakeLLM", (), {"prompts": prompts, "replies": replies})
