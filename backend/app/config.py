"""
Settings of the app.

Every environment variable is read HERE and nowhere else.
Values come from backend/.env (copy .env.example to start).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# Load backend/.env if it exists.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def _list_from_env(name: str, default: str) -> list[str]:
    """Turn "a,b,c" into ["a", "b", "c"]."""
    return [item.strip() for item in os.getenv(name, default).split(",") if item.strip()]


def _env(name: str, default: str = "") -> str:
    """One variable as clean text: spaces and quotes around the value removed."""
    value = os.getenv(name, "").strip().strip("\"'").strip()
    return value or default


@dataclass
class Settings:
    host: str = field(default_factory=lambda: os.getenv("BACKEND_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("BACKEND_PORT", "8000")))
    cors_origins: list[str] = field(
        default_factory=lambda: _list_from_env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    )
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DATA_DIR", "./data")).resolve())
    max_upload_bytes: int = field(default_factory=lambda: int(os.getenv("MAX_UPLOAD_BYTES", str(1024 * 1024 * 1024))))

    # ---- The LLM. No key = the app works with its rules only and says so in the results. ----
    # The variable names are the ones of the Dentsu .env (the same block works as it is):
    #   OPENAI_API_KEY, END_POINT, DEPLOYMENT, OPENAI_API_VERSION
    # END_POINT set   -> the Dentsu / Azure OpenAI gateway (model = DEPLOYMENT)
    # END_POINT empty -> plain OpenAI (model = OPENAI_MODEL)
    openai_api_key: str = field(default_factory=lambda: _env("OPENAI_API_KEY"))
    azure_endpoint: str = field(default_factory=lambda: _env("END_POINT"))
    azure_deployment: str = field(default_factory=lambda: _env("DEPLOYMENT", "gpt-4.1-mini"))
    azure_api_version: str = field(default_factory=lambda: _env("OPENAI_API_VERSION", "2024-10-21"))
    openai_model: str = field(default_factory=lambda: _env("OPENAI_MODEL", "gpt-4.1-mini"))

    @property
    def llm_provider_resolved(self) -> str:
        """"azure" (the gateway) when END_POINT is set, else "openai"."""
        return "azure" if self.azure_endpoint else "openai"

    @property
    def jobs_dir(self) -> Path:
        """All jobs live in DATA_DIR/jobs/<job_id>/"""
        return self.data_dir / "jobs"
