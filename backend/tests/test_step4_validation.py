"""
Step 4 - Data validation (validation.R). Also checks that step 5 runs in the same call.

Part A calls build_llm_input(), steps.validation.run() and steps.ambiguity.run() directly.
Part B calls the API endpoints (APIs 15-18).
"""
from __future__ import annotations

import json

import pytest
from openpyxl import load_workbook

from app.models.results import AmbiguityResult, ValidationResult
from app.services.llm_input import build_llm_input
from app.steps import ambiguity as ambiguity_step
from app.steps import json_builder as json_step
from app.steps import mapping as mapping_step
from app.steps import validation as validation_step
from conftest import complete


@pytest.fixture
def json_ready(store):
    """A JobContext whose step 3 JSON files exist."""
    job = store.create("DEMO")
    ctx = store.context(job)
    json_step.run(ctx, mapping_step.run(ctx).questions)
    return ctx


# ---------------------------------------------------------------- A: run() directly
def test_llm_input_has_no_extra_fields(json_ready):
    # add a field that must never reach the LLM
    path = json_ready.json_dir / "sav_metadata.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    meta["variables"][0]["answers"] = [1, 2, 3]
    path.write_text(json.dumps(meta), encoding="utf-8")

    llm_input = build_llm_input(json_ready)
    assert "answers" not in llm_input.model_dump_json()
    assert llm_input.questions and llm_input.variables


def test_validation_run(json_ready):
    result = validation_step.run(json_ready, build_llm_input(json_ready), "Treat 98 as refused")

    assert isinstance(result, ValidationResult)
    assert result.placeholder is True and result.used_instructions is True
    script = (json_ready.scripts_dir / "validation.R").read_text(encoding="utf-8")
    assert "#   Treat 98 as refused" in script
    assert "# ---- Q2:" in script and "with(df, Q1 %in% c(1, 2))" in script
    assert "Q11" in [u.question_id for u in result.unclear]


def test_ambiguity_run(json_ready):
    llm_input = build_llm_input(json_ready)
    validation = validation_step.run(json_ready, llm_input, "")
    result = ambiguity_step.run(json_ready, llm_input, validation)

    assert isinstance(result, AmbiguityResult)
    assert len(result.items) == len(validation.unclear)
    ws = load_workbook(json_ready.reports_dir / "ambiguities.xlsx").active
    assert [c.value for c in ws[1]] == ["Question", "Question text", "Issue", "Suggestion", "Decision"]
    assert ws.max_row == len(result.items) + 1


# ---------------------------------------------------------------- B: the API
def test_generate_409_before_json(client, uploaded_job_id):
    r = client.post(f"/api/jobs/{uploaded_job_id}/validation/generate")
    assert r.status_code == 409 and "Step 3 (Create JSON)" in r.json()["detail"]


def test_instructions_generate_copy_download(client, uploaded_job_id):
    base = f"/api/jobs/{uploaded_job_id}/validation"
    client.post(f"/api/jobs/{uploaded_job_id}/json")
    r = client.post(f"{base}/generate")
    assert r.status_code == 409 and "not confirmed" in r.json()["detail"]     # Next not clicked on step 3
    complete(client, uploaded_job_id, "json")

    r = client.put(f"{base}/instructions", json={"text": "Treat 98 as refused"})
    assert r.status_code == 200 and r.json() == {"text": "Treat 98 as refused"}

    r = client.post(f"{base}/generate")
    assert r.status_code == 200
    assert r.json()["used_instructions"] is True and r.json()["placeholder"] is True

    steps = client.get(f"/api/jobs/{uploaded_job_id}").json()["steps"]
    assert steps["validation"] == "ready" and steps["ambiguity"] == "ready"

    text = client.get(f"{base}/script/text")
    assert text.status_code == 200 and "Treat 98 as refused" in text.text

    dl = client.get(f"{base}/script/download")
    assert dl.status_code == 200 and 'filename="DEMO_validation.R"' in dl.headers["content-disposition"]


def test_new_instructions_make_steps_4_to_6_stale(client, uploaded_job_id):
    base = f"/api/jobs/{uploaded_job_id}/validation"
    client.post(f"/api/jobs/{uploaded_job_id}/json")
    complete(client, uploaded_job_id, "json")
    client.post(f"{base}/generate")

    client.put(f"{base}/instructions", json={"text": "new text"})
    steps = client.get(f"/api/jobs/{uploaded_job_id}").json()["steps"]
    assert steps["json"] == "done"
    assert steps["validation"] == "stale" and steps["ambiguity"] == "stale"
    assert client.get(f"{base}/script/text").status_code == 409


def test_instructions_too_long(client, job_id):
    r = client.put(f"/api/jobs/{job_id}/validation/instructions", json={"text": "x" * 20001})
    assert r.status_code == 400
