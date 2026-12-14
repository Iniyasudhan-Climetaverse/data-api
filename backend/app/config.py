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


@dataclass
class Settings:
    host: str = field(default_factory=lambda: os.getenv("BACKEND_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("BACKEND_PORT", "8000")))
    cors_origins: list[str] = field(
        default_factory=lambda: _list_from_env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    )
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DATA_DIR", "./data")).resolve())
    max_upload_bytes: int = field(default_factory=lambda: int(os.getenv("MAX_UPLOAD_BYTES", str(1024 * 1024 * 1024))))
    # OpenAI (the LLM). No key = the app works with its rules only and says so in the results.
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    openai_model: str = field(default_factory=lambda: os.getenv("OPENAI_MODEL", "gpt-4.1-mini"))

    @property
    def jobs_dir(self) -> Path:
        """All jobs live in DATA_DIR/jobs/<job_id>/"""
        return self.data_dir / "jobs"
