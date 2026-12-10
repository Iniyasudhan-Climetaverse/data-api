"""
Step 3 - Create JSON.

Part A calls steps.json_builder.run() directly and checks the JsonResult and the files.
Part B calls the API endpoints (APIs 12-14).
"""
from __future__ import annotations

import json

from app.models.results import JsonResult
from app.steps import json_builder as json_step
from app.steps import mapping as mapping_step
from conftest import DATA, complete, upload


# ---------------------------------------------------------------- A: run() directly
def test_run_writes_both_files(store):
    job = store.create("DEMO")
    ctx = store.context(job)
    questions = mapping_step.run(ctx).questions

    result = json_step.run(ctx, questions)

    assert isinstance(result, JsonResult)
    assert result.placeholder is True
    assert [f.name for f in result.files] == ["questionnaire.json", "sav_metadata.json"]
    assert result.question_count == len(questions)

    q = json.loads((ctx.json_dir / "questionnaire.json").read_text(encoding="utf-8"))
    assert [x["id"] for x in q["questions"]] == [x.id for x in questions]

    meta = json.loads((ctx.json_dir / "sav_metadata.json").read_text(encoding="utf-8"))
    assert len(meta["variables"]) == result.variable_count
    # metadata only: every variable has exactly these keys, no answer values
    assert all(set(v) == {"name", "label", "type", "value_labels"} for v in meta["variables"])


# ---------------------------------------------------------------- B: the API
def test_create_json_409_before_mapping(client, job_id):
    r = client.post(f"/api/jobs/{job_id}/json")
    assert r.status_code == 409
    assert "Step 2 (Check questions)" in r.json()["detail"]


def test_create_get_download_json(client, uploaded_job_id):
    base = f"/api/jobs/{uploaded_job_id}/json"
    assert client.get(f"{base}/questionnaire/text").status_code == 409     # not created yet

    r = client.post(base)
    assert r.status_code == 200 and r.json()["placeholder"] is True
    assert client.get(f"/api/jobs/{uploaded_job_id}").json()["steps"]["json"] == "ready"

    text = client.get(f"{base}/questionnaire/text")
    assert text.status_code == 200 and text.headers["content-type"].startswith("text/plain")
    assert json.loads(text.text)["study"] == "DEMO"

    dl = client.get(f"{base}/sav_metadata/download")
    assert dl.status_code == 200
    assert 'filename="DEMO_sav_metadata.json"' in dl.headers["content-disposition"]

    assert client.get(f"{base}/nope/text").status_code == 400


def test_json_uses_edited_questions(client, uploaded_job_id):
    client.patch(f"/api/jobs/{uploaded_job_id}/questions/Q11", json={"type": "OE", "variables": ["Q11"]})
    r = client.post(f"/api/jobs/{uploaded_job_id}/json")
    assert r.status_code == 409 and "not confirmed" in r.json()["detail"]     # edited: Next on step 2 again
    complete(client, uploaded_job_id, "mapping")
    r = client.post(f"/api/jobs/{uploaded_job_id}/json").json()
    assert r["warnings"] == []          # Q11 is no longer UNKNOWN

    q = json.loads(client.get(f"/api/jobs/{uploaded_job_id}/json/questionnaire/text").text)
    q11 = next(x for x in q["questions"] if x["id"] == "Q11")
    assert q11["type"] == "OE" and q11["variables"] == ["Q11"]


def test_edit_makes_json_stale_and_blocks_copy(client, uploaded_job_id):
    client.post(f"/api/jobs/{uploaded_job_id}/json")
    client.patch(f"/api/jobs/{uploaded_job_id}/questions/Q1", json={"base": "QUAL == 1"})
    assert client.get(f"/api/jobs/{uploaded_job_id}").json()["steps"]["json"] == "stale"

    r = client.get(f"/api/jobs/{uploaded_job_id}/json/questionnaire/text")
    assert r.status_code == 409 and "out of date" in r.json()["detail"]

    upload(client, uploaded_job_id, "data", DATA)          # a new upload also makes it stale
    complete(client, uploaded_job_id, "mapping")
    assert client.post(f"/api/jobs/{uploaded_job_id}/json").status_code == 200
