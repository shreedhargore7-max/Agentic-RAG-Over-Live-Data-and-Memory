"""Chat screen. Start the API first: uvicorn app.api.server:app"""

import os

import requests
import streamlit as st

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")

st.set_page_config(page_title="Project Assistant", page_icon="🗂️", layout="centered")


def call_api(method: str, path: str, **body) -> dict:
    """Returns the API's answer, or {"answer": a readable problem}."""
    try:
        response = requests.request(
            method, f"{API_URL}{path}", json=body or None, timeout=300
        )
    except requests.exceptions.RequestException:
        return {
            "answer": f"I can't reach the API at {API_URL}. Start it with "
            "`uvicorn app.api.server:app` and try again."
        }
    data = response.json()
    if response.ok:
        return data
    return {"answer": f"The request was not accepted: {data.get('detail')}"}


def remember(role: str, content: str, details: dict | None = None) -> None:
    st.session_state.messages.append(
        {"role": role, "content": content, "details": details}
    )


def show_details(details: dict) -> None:
    for problem in details.get("source_errors") or []:
        st.warning(f"Could not read {problem}")
    if not details.get("redacted_evidence"):
        return
    with st.expander("How this was answered"):
        st.write("**Sources:** " + ", ".join(details.get("required_sources", [])))
        for question in details.get("sub_questions", []):
            st.write(f"- {question}")
        cited = [item["citation"] for item in details.get("citations", [])]
        st.write("**Cited:** " + (", ".join(cited) or "nothing"))
        if details.get("used_fallback"):
            st.write("The AI model was not used: this lists the evidence directly.")
        st.json(details["redacted_evidence"], expanded=False)


st.session_state.setdefault("messages", [])
st.session_state.setdefault("pending", None)

st.title("🗂️ Project Assistant")
st.caption("Answers from Jira, Gmail, Notion and project documents, with sources")

with st.sidebar:
    status = call_api("GET", "/health")
    if status.get("demo_mode"):
        st.info("Demo mode: using sample data. Nothing is sent.")
    st.write("**Try asking**")
    st.write("- What are the blockers in Project X?")
    st.write("- What are the deadlines?")
    st.write("- Create a Jira task to add password reset")
    if st.button("Clear chat", width="stretch"):
        st.session_state.messages = []
        st.session_state.pending = None
        st.rerun()

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        show_details(message["details"] or {})

# The buttons must be drawn on every run while an action is waiting. Streamlit
# reruns the script on a click, and a button that is not drawn again loses it.
pending = st.session_state.pending
if pending:
    approve, reject = st.columns(2)
    decision = None
    if approve.button("✅ Approve", width="stretch", type="primary"):
        decision = True
    if reject.button("❌ Reject", width="stretch"):
        decision = False
    if decision is not None:
        st.session_state.pending = None
        with st.spinner("Working..."):
            result = call_api("POST", f"/actions/{pending}", approved=decision)
        remember("assistant", result["answer"])
        st.rerun()

query = st.chat_input(
    "Approve or reject the action first" if pending else "Ask about your project",
    disabled=bool(pending),
)
if query:
    remember("user", query)
    with st.spinner("Checking your sources..."):
        result = call_api("POST", "/run", user_query=query)
    remember("assistant", result["answer"], result)
    st.session_state.pending = result.get("action_id")
    st.rerun()
