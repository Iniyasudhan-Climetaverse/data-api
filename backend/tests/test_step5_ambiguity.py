"""
Step 5 - Ambiguity list (APIs 19-20).

The step's run() is tested in test_step4_validation.py (test_ambiguity_run),
because it runs in the same call as step 4.
"""
from __future__ import annotations

from io import BytesIO

from openpyxl import load_workbook

from conftest import complete


def _generate(client, job_id):
    complete(client, job_id, "mapping")          # Next on step 2 (again, if a question was edited)
    client.post(f"/api/jobs/{job_id}/json")
    complete(client, job_id, "json")
    client.post(f"/api/jobs/{job_id}/validation/generate")


def test_ambiguities_409_before_validation(client, uploaded_job_id):
    client.post(f"/api/jobs/{uploaded_job_id}/json")
    r = client.get(f"/api/jobs/{uploaded_job_id}/ambiguities")
    assert r.status_code == 409 and "Step 5 (Ambiguity list)" in r.json()["detail"]
    assert client.get(f"/api/jobs/{uploaded_job_id}/ambiguities/download").status_code == 409


def test_get_ambiguity_list(client, uploaded_job_id):
    _generate(client, uploaded_job_id)
    r = client.get(f"/api/jobs/{uploaded_job_id}/ambiguities")
    assert r.status_code == 200
    body = r.json()
    assert body["placeholder"] is True
    assert body["report"]["name"] == "ambiguities.xlsx"
    q11 = next(i for i in body["items"] if i["question_id"] == "Q11")
    assert q11["question_text"] and q11["issue"] and q11["decision"] == ""


def test_download_ambiguities_xlsx(client, uploaded_job_id):
    _generate(client, uploaded_job_id)
    r = client.get(f"/api/jobs/{uploaded_job_id}/ambiguities/download")
    assert r.status_code == 200
    assert 'filename="DEMO_ambiguities.xlsx"' in r.headers["content-disposition"]

    ws = load_workbook(BytesIO(r.content)).active
    n_items = len(client.get(f"/api/jobs/{uploaded_job_id}/ambiguities").json()["items"])
    assert ws.max_row == n_items + 1                 # header + one row per item


def test_fixed_question_leaves_the_list(client, uploaded_job_id):
    client.patch(f"/api/jobs/{uploaded_job_id}/questions/Q11", json={"type": "OE", "variables": ["Q11"]})
    _generate(client, uploaded_job_id)
    ids = [i["question_id"] for i in client.get(f"/api/jobs/{uploaded_job_id}/ambiguities").json()["items"]]
    assert "Q11" not in ids


def test_edit_makes_ambiguities_stale(client, uploaded_job_id):
    _generate(client, uploaded_job_id)
    client.patch(f"/api/jobs/{uploaded_job_id}/questions/Q1", json={"base": "QUAL == 1"})
    r = client.get(f"/api/jobs/{uploaded_job_id}/ambiguities")
    assert r.status_code == 409 and "out of date" in r.json()["detail"]
