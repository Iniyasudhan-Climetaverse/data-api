"""
The ONE place that talks to the LLM.

Settings use the names of the Dentsu .env (see .env.example), so the same block works as it is:

    END_POINT set    -> the Dentsu AI gateway / Azure OpenAI:
                        OPENAI_API_KEY, END_POINT, DEPLOYMENT (the model), OPENAI_API_VERSION
    END_POINT empty  -> plain OpenAI (api.openai.com): OPENAI_API_KEY, OPENAI_MODEL

    llm_available()                 -> True when the chosen provider has everything it needs
    model_name()                    -> the deployment (azure) or model (openai) that is called
    provider_label()                -> "Azure OpenAI gateway" / "OpenAI", for messages
    setup_hint()                    -> what to set in backend/.env when the AI is not set up
    ask_json(task, payload)         -> the model's answer as a dict (JSON)

RULE: the payload may hold questionnaire text, variable names, variable labels and value labels.
NEVER respondents' answers. Callers build the payload from the questionnaire and the .sav METADATA only.

With no AI set up the app still works: every caller has a rules-only path and says so in its warnings.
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
    the certificates Windows/macOS trust, so the call to the LLM works there too. Harmless elsewhere."""
    try:
        import truststore

        truststore.inject_into_ssl()
    except ImportError:
        pass


# ---------------------------------------------------------------- what is set up
def _missing(settings: Settings) -> list[str]:
    """The settings the chosen provider still needs (names as written in backend/.env)."""
    need = {"OPENAI_API_KEY": settings.openai_api_key}
    if settings.llm_provider_resolved == "azure":
        need["END_POINT"] = settings.azure_endpoint
        need["DEPLOYMENT"] = settings.azure_deployment
    return [name for name, value in need.items() if not value]


def llm_available() -> bool:
    return not _missing(Settings())


def model_name() -> str:
    s = Settings()
    return s.azure_deployment if s.llm_provider_resolved == "azure" else s.openai_model


def provider_label() -> str:
    return "Azure OpenAI gateway" if Settings().llm_provider_resolved == "azure" else "OpenAI"


def setup_hint() -> str:
    """One sentence for a warning: what is missing in backend/.env."""
    missing = _missing(Settings())
    if not missing:
        return ""
    return f"No AI is set up: set {', '.join(missing)} in backend/.env."


# ---------------------------------------------------------------- the call
def _client(settings: Settings, timeout: float):
    """The SDK client for the chosen provider."""
    if settings.llm_provider_resolved == "azure":
        from openai import AzureOpenAI

        return AzureOpenAI(
            azure_endpoint=settings.azure_endpoint,
            api_key=settings.openai_api_key,
            api_version=settings.azure_api_version,
            timeout=timeout,
        )
    from openai import OpenAI

    return OpenAI(api_key=settings.openai_api_key, timeout=timeout)


def _is_temperature_error(e: Exception) -> bool:
    """Some models (o-series, gpt-5) only accept the default temperature and answer 400 when it is set."""
    return type(e).__name__ == "BadRequestError" and "temperature" in str(e).lower()


def ask_json(task: str, payload: dict, timeout: float = 120.0) -> dict:
    """
    Sends `task` (what to do + the JSON shape wanted) and `payload` (the data, as JSON) to the model.
    Returns the parsed JSON answer. Raises LlmError on any problem.
    """
    settings = Settings()
    missing = _missing(settings)
    if missing:
        raise LlmError(setup_hint())
    try:
        _use_windows_certificates()
        client = _client(settings, timeout)
        request = dict(
            model=model_name(),                  # azure: the DEPLOYMENT name; openai: the model name
            temperature=0,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": f"{task}\n\nDATA (JSON):\n{json.dumps(payload, ensure_ascii=False)}"},
            ],
        )
        try:
            response = client.chat.completions.create(**request)
        except Exception as e:
            if not _is_temperature_error(e):
                raise
            request.pop("temperature")           # this model only takes its default: ask again without it
            response = client.chat.completions.create(**request)
        return json.loads(response.choices[0].message.content or "{}")
    except LlmError:
        raise
    except Exception as e:                       # network, key, quota, bad JSON ...
        raise LlmError(_plain_message(e)) from e


def _plain_message(e: Exception) -> str:
    """A short message a user understands, instead of the raw error."""
    name = type(e).__name__
    settings = Settings()
    who = provider_label()
    if name in ("AuthenticationError", "PermissionDeniedError"):
        return f"The AI could not be used: {who} did not accept the key (OPENAI_API_KEY) in backend/.env."
    if name == "RateLimitError":
        return f"The AI could not be used: {who} has no quota left or too many requests. Try again later."
    if name in ("APIConnectionError", "APITimeoutError"):
        return f"The AI could not be used: {who} could not be reached (network, VPN or firewall)."
    if name == "NotFoundError":
        if settings.llm_provider_resolved == "azure":
            return (f"The AI could not be used: the deployment '{settings.azure_deployment}' or the endpoint was not found. "
                    "Check DEPLOYMENT, END_POINT and OPENAI_API_VERSION in backend/.env.")
        return f"The AI could not be used: the model '{settings.openai_model}' was not found. Check OPENAI_MODEL in backend/.env."
    if name == "BadRequestError" and "content" in str(e).lower() and "filter" in str(e).lower():
        return "The AI could not be used: the content filter of the AI service blocked the request."
    if name == "JSONDecodeError":
        return "The AI could not be used: its answer was not in the expected format. Try again."
    return f"The AI could not be used ({name})."
