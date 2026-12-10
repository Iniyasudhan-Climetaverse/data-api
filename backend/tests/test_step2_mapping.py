"""
Step 2 - Check questions (mapping).

Part A calls steps.mapping.run() directly and checks the MappingResult.
Part B calls the API endpoints (APIs 9-11).
"""
from __future__ import annotations

from app.models.enums import QuestionType, StepName, StepStatus
from app.models.results import MappingResult
from app.steps import mapping as mapping_step
from conftest import DATA, QUESTIONNAIRE, RULES, upload


# ---------------------------------------------------------------- A: run() directly
def test_run_returns_mapping_result(store):
    job = store.create("DEMO")
    result = mapping_step.run(store.context(job))

    assert isinstance(result, MappingResult)
    assert result.placeholder is True
    assert [q.order for q in result.questions] == list(range(1, len(result.questions) + 1))
    q3 = next(q for q in result.questions if q.id == "Q3")
    assert q3.type == QuestionType.MR and q3.variables[0] == "Q3_1"


# ---------------------------------------------------------------- B: the API
def test_questions_409_before_upload(client, job_id):
    upload(client, job_id, "questionnaire", QUESTIONNAIRE)        # data file still missing
    r = client.get(f"/api/jobs/{job_id}/questions")
    assert r.status_code == 409
    assert "Step 1 (Upload files)" in r.json()["detail"]


def test_mapping_runs_after_both_uploads(client, uploaded_job_id):
    job = client.get(f"/api/jobs/{uploaded_job_id}").json()
    assert job["steps"]["mapping"] == "done"

    r = client.get(f"/api/jobs/{uploaded_job_id}/questions")
    assert r.status_code == 200
    body = r.json()
    assert body["placeholder"] is True
    assert {q["type"] for q in body["questions"]} >= {"SR", "MR", "NUM", "OE", "GRID", "DISPLAY", "UNKNOWN"}


def test_get_one_question(client, uploaded_job_id):
    r = client.get(f"/api/jobs/{uploaded_job_id}/questions/Q2")
    assert r.status_code == 200 and r.json()["base"] == "Q1 %in% c(1, 2)"
    assert client.get(f"/api/jobs/{uploaded_job_id}/questions/NOPE").status_code == 404


def test_update_question(client, uploaded_job_id):
    r = client.patch(f"/api/jobs/{uploaded_job_id}/questions/Q11",
                     json={"type": "OE", "variables": [" Q11 ", "Q11"], "base": "QUAL == 1"})
    assert r.status_code == 200
    q = r.json()
    assert q["type"] == "OE" and q["variables"] == ["Q11"] and q["base"] == "QUAL == 1" and q["edited"] is True

    # the edit is saved, and step 2 needs Next again
    assert client.get(f"/api/jobs/{uploaded_job_id}/questions/Q11").json()["type"] == "OE"
    assert client.get(f"/api/jobs/{uploaded_job_id}").json()["steps"]["mapping"] == "ready"


def test_update_question_bad_values(client, uploaded_job_id):
    url = f"/api/jobs/{uploaded_job_id}/questions/Q1"
    assert client.patch(url, json={"type": "XYZ"}).status_code == 400
    assert client.patch(url, json={"variables": [""]}).status_code == 400
    assert client.patch(url, json={"base": "  "}).status_code == 400


def test_edit_and_upload_make_later_steps_stale(client, store, uploaded_job_id):
    # pretend step 3 and 4 were done
    job = store.get(uploaded_job_id)
    job.steps[StepName.JSON] = StepStatus.DONE
    job.steps[StepName.VALIDATION] = StepStatus.DONE
    store.save(job)

    client.patch(f"/api/jobs/{uploaded_job_id}/questions/Q1", json={"base": "QUAL == 1"})
    steps = client.get(f"/api/jobs/{uploaded_job_id}").json()["steps"]
    assert steps["json"] == "stale" and steps["validation"] == "stale"
    assert steps["ambiguity"] == "not_started"        # never done, so it stays not_started


def test_reupload_reruns_mapping_but_rules_does_not(client, uploaded_job_id):
    url = f"/api/jobs/{uploaded_job_id}/questions/Q1"
    client.patch(url, json={"type": "NUM"})

    upload(client, uploaded_job_id, "rules", RULES)               # optional file: edits kept
    assert client.get(url).json()["type"] == "NUM"

    upload(client, uploaded_job_id, "data", DATA)                 # required file: mapping re-runs
    assert client.get(url).json()["type"] == "SR"
