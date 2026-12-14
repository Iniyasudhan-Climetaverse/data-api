"""
The ONE place that talks to the LLM (OpenAI).

    llm_available()                 -> True when OPENAI_API_KEY is set in backend/.env
    ask_json(task, payload)         -> the model's answer as a dict (JSON)

RULE: the payload may hold questionnaire text, variable names, variable labels and value labels.
NEVER respondents' answers. Callers build the payload from the questionnaire and the .sav METADATA only.

With no key the app still works: every caller has a rules-only path and says so in its warnings.
"""
from __future__ import annotations

import json

from app.config import Settings

_SYSTEM = (
    "You help survey data processors at a research organisation. You get questionnaire text and "
    "data-file metadata (variable names and labels), never respondent answers. Answer ONLY with JSON "
    "in the exact shape asked for. If you are not sure, leave the item out rather than guess."
)


class LlmError(Exception):
    """The LLM could not be reached or gave an answer that is not JSON."""


def _use_windows_certificates() -> None:
    """Company networks often inspect HTTPS with their own certificate. truststore makes Python trust
    the certificates Windows/macOS trust, so the call to OpenAI works there too. Harmless elsewhere."""
    try:
        import truststore

        truststore.inject_into_ssl()
    except ImportError:
        pass


def llm_available() -> bool:
    return bool(Settings().openai_api_key)


def model_name() -> str:
    return Settings().openai_model


def ask_json(task: str, payload: dict, timeout: float = 120.0) -> dict:
    """
    Sends `task` (what to do + the JSON shape wanted) and `payload` (the data, as JSON) to the model.
    Returns the parsed JSON answer. Raises LlmError on any problem.
    """
    settings = Settings()
    if not settings.openai_api_key:
        raise LlmError("No OpenAI key: set OPENAI_API_KEY in backend/.env.")
    try:
        _use_windows_certificates()
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key, timeout=timeout)
        response = client.chat.completions.create(
            model=settings.openai_model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": f"{task}\n\nDATA (JSON):\n{json.dumps(payload, ensure_ascii=False)}"},
            ],
        )
        return json.loads(response.choices[0].message.content or "{}")
    except LlmError:
        raise
    except Exception as e:                     # network, key, quota, bad JSON ...
        raise LlmError(_plain_message(e)) from e


def _plain_message(e: Exception) -> str:
    """A short message a user understands, instead of the raw error."""
    name = type(e).__name__
    if name == "AuthenticationError":
        return "The AI could not be used: the OpenAI key in backend/.env is not valid."
    if name == "RateLimitError":
        return "The AI could not be used: the OpenAI account has no credit left or too many requests. Try again later."
    if name in ("APIConnectionError", "APITimeoutError"):
        return "The AI could not be used: OpenAI could not be reached (network or firewall)."
    if name == "NotFoundError":
        return f"The AI could not be used: the model '{Settings().openai_model}' was not found. Check OPENAI_MODEL in backend/.env."
    if name == "JSONDecodeError":
        return "The AI could not be used: its answer was not in the expected format. Try again."
    return f"The AI could not be used ({name})."
