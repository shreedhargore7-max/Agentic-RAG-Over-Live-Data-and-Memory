"""Checks that an answer cites evidence, and only evidence that exists."""

import re
from typing import Any, Dict, List

from app.agent.answer_agent import NOT_FOUND, build_citation_id

CITATION = re.compile(r"\[((?:JIRA|GMAIL|NOTION|RAG)\s*:[^\]]+)\]", re.IGNORECASE)


def _normalize(citation: str) -> str:
    source, _, identifier = citation.partition(":")
    return f"{source.strip()}:{' '.join(identifier.split())}".lower()


def validate_citations(
    answer: str,
    evidence: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Compare every [SOURCE: id] in the answer with the retrieved evidence.

    This proves that each cited item was really retrieved. It does not prove
    that the sentence next to the citation is a correct reading of it.
    """
    answer = (answer or "").strip()
    if not answer:
        return {"passed": False, "citations": [], "errors": ["Answer is empty."]}

    known: Dict[str, Dict[str, Any]] = {}
    for index, item in enumerate(evidence, start=1):
        label = build_citation_id(item.get("source", "unknown"), item, index)
        known.setdefault(
            _normalize(label),
            {"citation": label, "source": item.get("source"), "evidence_index": index},
        )

    cited = list(dict.fromkeys(_normalize(match) for match in CITATION.findall(answer)))
    errors = [
        f"The answer cites evidence that was not retrieved: {citation}"
        for citation in cited
        if citation not in known
    ]
    if not cited and evidence and answer != NOT_FOUND:
        errors.append("The answer does not cite any evidence.")

    return {
        "passed": not errors,
        "citations": [known[citation] for citation in cited if citation in known],
        "errors": errors,
    }
