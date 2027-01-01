"""LLM client (OpenRouter, through its OpenAI-compatible API)."""

from openai import OpenAI

from app.config import get_env, require_env

DEFAULT_MODEL = "openai/gpt-oss-20b"
MAX_TOKENS = 1024
TEMPERATURE = 0.2

_client = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=require_env("OPENROUTER_API_KEY"),
            timeout=60,
            max_retries=1,
        )
    return _client


def ask_llm(prompt: str) -> str:
    """Return the model's answer. Raises when the model is unavailable.

    Every caller has a deterministic fallback for that case.
    """
    if not prompt or not prompt.strip():
        return ""
    response = _get_client().chat.completions.create(
        model=get_env("OPENROUTER_MODEL", DEFAULT_MODEL),
        messages=[{"role": "user", "content": prompt}],
        max_tokens=MAX_TOKENS,
        temperature=TEMPERATURE,
    )
    content = response.choices[0].message.content if response.choices else ""
    return content.strip() if content else ""
