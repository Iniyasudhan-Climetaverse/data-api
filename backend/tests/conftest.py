"""
Shared test setup.

Every test gets its own empty DATA_DIR (a temporary folder), so tests never touch real jobs.

Run all tests (from the backend folder):   python -m pytest -q
"""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings          # pytest.ini adds backend/ to the import path
from app.services.jobs import JobStore
from main import create_app

BACKEND_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = BACKEND_DIR.parent / "sample_data"
QUESTIONNAIRE = SAMPLE_DIR / "DEMO_Questionnaire.docx"
DATA = SAMPLE_DIR / "DEMO_Data.sav"
RULES = SAMPLE_DIR / "DEMO_Rules.xlsx"
OTHER = SAMPLE_DIR / "DEMO_Other.csv"


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(data_dir=tmp_path / "data")


@pytest.fixture
def store(settings) -> JobStore:
    return JobStore(settings)


@pytest.fixture
def client(settings) -> TestClient:
    return TestClient(create_app(settings))


@pytest.fixture
def job_id(client) -> str:
    """A new, empty job."""
    return client.post("/api/jobs", json={"study_name": "DEMO"}).json()["id"]


def upload(client: TestClient, job_id: str, kind: str, path: Path):
    """Upload one sample file to API 5/6/7 (kind = questionnaire, data or rules)."""
    with open(path, "rb") as fh:
        return client.post(f"/api/jobs/{job_id}/files/{kind}", files={"file": (path.name, fh)})


def complete(client: TestClient, job_id: str, *steps: str) -> None:
    """Click "Next" on each step (API 27), e.g. complete(client, job_id, "json")."""
    for step in steps:
        r = client.post(f"/api/jobs/{job_id}/steps/{step}/complete")
        assert r.status_code == 200, r.json()


@pytest.fixture
def uploaded_job_id(client, job_id) -> str:
    """A job with the two required files uploaded, and steps 1 and 2 confirmed with Next."""
    assert upload(client, job_id, "questionnaire", QUESTIONNAIRE).status_code == 200
    assert upload(client, job_id, "data", DATA).status_code == 200
    complete(client, job_id, "upload", "mapping")
    return job_id
