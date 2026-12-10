"""
Step 6 - Data cleaning.

Part A calls steps.cleaning.run() directly and checks the CleaningResult and the 3 files.
Part B calls the API endpoints (APIs 21-26), including a full run of all 6 steps.
"""
from __future__ import annotations

import shutil
from io import BytesIO

from openpyxl import load_workbook

from app.models.results import CleaningResult
from app.services.llm_input import build_llm_input
from app.steps import ambiguity as ambiguity_step
from app.steps import cleaning as cleaning_step
from app.steps import json_builder as json_step
from app.steps import mapping as mapping_step
from app.steps import validation as validation_step
from conftest import DATA, QUESTIONNAIRE, complete, upload


# ---------------------------------------------------------------- A: run() directly
def test_cleaning_run(store):
    job = store.create("DEMO")
    ctx = store.context(job)
    shutil.copy(DATA, ctx.inputs_dir / "data.sav")
    ctx.data_path = ctx.inputs_dir / "data.sav"
    json_step.run(ctx, mapping_step.run(ctx).questions)
    llm_input = build_llm_input(ctx)
    ambiguities = ambiguity_step.run(ctx, llm_input, validation_step.run(ctx, llm_input, ""))

    result = cleaning_step.run(ctx, llm_input, "Blank answers outside the base", ambiguities)

    assert isinstance(result, CleaningResult)
    assert result.placeholder is True and result.used_instructions is True
    assert (ctx.scripts_dir / "cleaning.R").is_file()
    assert (ctx.reports_dir / "cleaning_report.xlsx").is_file()
    assert (ctx.outputs_dir / "cleaned.sav").read_bytes() == DATA.read_bytes()   # dummy = unchanged copy
    assert {c.question_id for c in result.changes} == {"Q2", "Q9"}               # Q4, Q10 are still open
    assert any("Q10" in w for w in result.warnings)


# ---------------------------------------------------------------- B: the API
def test_generate_409_before_validation(client, uploaded_job_id):
    client.post(f"/api/jobs/{uploaded_job_id}/json")
    complete(client, uploaded_job_id, "json")
    r = client.post(f"/api/jobs/{uploaded_job_id}/cleaning/generate")
    assert r.status_code == 409 and "Step 4 (Data validation)" in r.json()["detail"]
    assert client.get(f"/api/jobs/{uploaded_job_id}/cleaning/script/text").status_code == 409


def test_full_run_all_six_steps(client, job_id):
    """Upload -> mapping -> JSON -> validation (+ambiguity) -> cleaning -> every download."""
    base = f"/api/jobs/{job_id}"
    assert upload(client, job_id, "questionnaire", QUESTIONNAIRE).status_code == 200
    assert upload(client, job_id, "data", DATA).status_code == 200
    complete(client, job_id, "upload")                                    # Next on step 1
    assert client.patch(f"{base}/questions/Q11", json={"type": "OE", "variables": ["Q11"]}).status_code == 200
    complete(client, job_id, "mapping")                                   # Next on step 2
    assert client.post(f"{base}/json").status_code == 200
    complete(client, job_id, "json")                                      # Next on step 3
    assert client.post(f"{base}/validation/generate").status_code == 200
    complete(client, job_id, "validation", "ambiguity")                   # Next on steps 4 and 5

    assert client.put(f"{base}/cleaning/instructions", json={"text": "Blank answers outside the base"}).status_code == 200
    r = client.post(f"{base}/cleaning/generate")
    assert r.status_code == 200 and r.json()["used_instructions"] is True
    assert client.get(base).json()["steps"]["cleaning"] == "ready"
    complete(client, job_id, "cleaning")                                  # "Finish" on step 6

    assert all(s == "done" for s in client.get(base).json()["steps"].values())

    text = client.get(f"{base}/cleaning/script/text")
    assert text.status_code == 200 and "Blank answers outside the base" in text.text

    downloads = {
        "cleaning/script/download": "DEMO_cleaning.R",
        "cleaning/report/download": "DEMO_cleaning_report.xlsx",
        "cleaning/data/download": "DEMO_cleaned.sav",
    }
    for path, name in downloads.items():
        d = client.get(f"{base}/{path}")
        assert d.status_code == 200 and f'filename="{name}"' in d.headers["content-disposition"]

    report = load_workbook(BytesIO(client.get(f"{base}/cleaning/report/download").content))
    assert report.sheetnames == ["Changes", "Info"]
    assert client.get(f"{base}/cleaning/data/download").content == DATA.read_bytes()


def test_cleaning_becomes_stale(client, uploaded_job_id):
    base = f"/api/jobs/{uploaded_job_id}"
    client.post(f"{base}/json")
    complete(client, uploaded_job_id, "json")
    client.post(f"{base}/validation/generate")
    complete(client, uploaded_job_id, "validation", "ambiguity")
    client.post(f"{base}/cleaning/generate")

    client.put(f"{base}/cleaning/instructions", json={"text": "new"})          # only step 6 goes stale
    steps = client.get(base).json()["steps"]
    assert steps["validation"] == "done" and steps["cleaning"] == "stale"
    assert client.get(f"{base}/cleaning/data/download").status_code == 409

    client.post(f"{base}/cleaning/generate")
    client.post(f"{base}/validation/generate")                                # new validation -> step 6 stale
    assert client.get(base).json()["steps"]["cleaning"] == "stale"
