"""
Step 1 - Upload files.

Part A calls steps.upload.run() directly and checks the UploadResult.
Part B calls the API endpoints (APIs 2-8).
"""
from __future__ import annotations

import shutil

from app.models.enums import FileKind
from app.models.results import UploadResult
from app.steps import upload as upload_step
from conftest import DATA, OTHER, QUESTIONNAIRE, RULES, complete, upload


# ---------------------------------------------------------------- A: run() directly
def test_run_returns_upload_result(store):
    job = store.create("DEMO")
    ctx = store.context(job)
    dest = ctx.inputs_dir / "data.sav"
    shutil.copy(DATA, dest)

    result = upload_step.run(ctx, FileKind.DATA, dest, "DEMO_Data.sav")

    assert isinstance(result, UploadResult)
    assert result.kind == FileKind.DATA
    assert result.file_name == "DEMO_Data.sav"
    assert result.size_bytes == DATA.stat().st_size
    assert result.placeholder is True


# ---------------------------------------------------------------- B: the API
def test_create_get_delete_job(client):
    job = client.post("/api/jobs", json={"study_name": "My Study 1"}).json()
    assert job["study_name"] == "My_Study_1"
    assert all(status == "not_started" for status in job["steps"].values())

    assert client.get(f"/api/jobs/{job['id']}").status_code == 200
    assert client.delete(f"/api/jobs/{job['id']}").json() == {"deleted": job["id"]}
    assert client.get(f"/api/jobs/{job['id']}").status_code == 404


def test_step1_done_only_after_both_files_and_next(client, job_id):
    r = upload(client, job_id, "questionnaire", QUESTIONNAIRE)
    assert r.status_code == 200 and r.json()["placeholder"] is True
    assert client.get(f"/api/jobs/{job_id}").json()["steps"]["upload"] == "not_started"
    assert client.post(f"/api/jobs/{job_id}/steps/upload/complete").status_code == 409   # data file missing

    upload(client, job_id, "data", DATA)
    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["steps"]["upload"] == "ready"           # files are there, Next not clicked yet
    assert job["steps"]["mapping"] == "ready"          # step 2 ran on its own

    complete(client, job_id, "upload")                 # the user clicks Next
    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["steps"]["upload"] == "done"
    assert job["steps"]["mapping"] == "ready"          # step 2 waits for its own Next
    assert job["questionnaire"]["original_name"] == "DEMO_Questionnaire.docx"
    assert job["data"]["stored_path"] == "inputs/data.sav"


def test_optional_files(client, uploaded_job_id):
    assert upload(client, uploaded_job_id, "rules", RULES).status_code == 200

    with open(OTHER, "rb") as f1, open(DATA, "rb") as f2:
        r = client.post(f"/api/jobs/{uploaded_job_id}/files/other",
                        files=[("files", (OTHER.name, f1)), ("files", ("extra.sav", f2))])
    assert r.status_code == 200
    assert [x["file_name"] for x in r.json()] == ["DEMO_Other.csv", "extra.sav"]
    assert len(client.get(f"/api/jobs/{uploaded_job_id}").json()["other_files"]) == 2


def test_wrong_file_type_is_rejected(client, job_id):
    # wrong extension
    r = upload(client, job_id, "data", QUESTIONNAIRE)
    assert r.status_code == 400 and ".sav" in r.json()["detail"]
    # right extension, wrong content
    r = client.post(f"/api/jobs/{job_id}/files/data", files={"file": ("fake.sav", b"hello")})
    assert r.status_code == 400 and "does not look like" in r.json()["detail"]
    # empty file
    r = client.post(f"/api/jobs/{job_id}/files/questionnaire", files={"file": ("q.docx", b"")})
    assert r.status_code == 400


def test_unknown_job_is_404(client):
    assert client.get("/api/jobs/000000000000").status_code == 404
    assert client.get("/api/jobs/../../etc").status_code == 404


def test_complete_needs_the_step_before(client, job_id):
    upload(client, job_id, "questionnaire", QUESTIONNAIRE)
    upload(client, job_id, "data", DATA)
    r = client.post(f"/api/jobs/{job_id}/steps/mapping/complete")      # step 1 not confirmed yet
    assert r.status_code == 409 and "Step 1 (Upload files) is not confirmed" in r.json()["detail"]
    assert client.post(f"/api/jobs/{job_id}/steps/json/complete").status_code == 409
    assert client.post(f"/api/jobs/{job_id}/steps/nope/complete").status_code == 400
