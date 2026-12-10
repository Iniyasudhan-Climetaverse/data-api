"""
JobStore - keeps every job on disk, one folder per job:

    DATA_DIR/jobs/<job_id>/
        job.json      the Job (status of each step, uploaded files, questions, ...)
        inputs/       uploaded files (questionnaire.docx, data.sav, rules.xlsx, other/...)
        json/         step 3: questionnaire.json, sav_metadata.json
        scripts/      step 4 and 6: validation.R, cleaning.R
        reports/      step 5 and 6: ambiguities.xlsx, cleaning_report.xlsx
        outputs/      step 6: cleaned .sav

It also holds the step status rules:
    require_step()     -> 409 if the needed step is not done (confirmed with Next) or out of date
    require_output()   -> 409 if the step has no up-to-date results to show or download
    mark_ready()       -> a step ran; it waits for the user to click Next
    complete_step()    -> the user clicked Next: the step is done
    mark_stale_from()  -> an input changed, so this step and every later step with results become "stale"
"""
from __future__ import annotations

import re
import shutil
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import Settings
from app.core.errors import ConflictError, NotFoundError
from app.models.enums import STEP_ORDER, STEP_TITLES, FileKind, StepName, StepStatus
from app.models.job import Job, JobContext, UploadedFile

SUBFOLDERS = ["inputs", "json", "scripts", "reports", "outputs"]


def now_text() -> str:
    """Current time as text, e.g. 2026-12-10T09:30:00+00:00"""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class JobStore:
    def __init__(self, settings: Settings):
        self.root = settings.jobs_dir
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()   # only one request writes a job.json at a time

    # ------------------------------------------------------------------ create / read / save / delete
    def create(self, study_name: str) -> Job:
        job = Job(id=uuid.uuid4().hex[:12], study_name=study_name, created_at=now_text())
        for name in SUBFOLDERS:
            (self.job_dir(job.id) / name).mkdir(parents=True, exist_ok=True)
        self.save(job)
        return job

    def get(self, job_id: str) -> Job:
        # Job ids are 12 hex characters. Checking this also stops paths like "../.."
        if not re.fullmatch(r"[0-9a-f]{12}", job_id):
            raise NotFoundError(f"Job '{job_id}' was not found.")
        path = self.job_dir(job_id) / "job.json"
        if not path.is_file():
            raise NotFoundError(f"Job '{job_id}' was not found.")
        return Job.model_validate_json(path.read_text(encoding="utf-8"))

    def save(self, job: Job) -> None:
        with self._lock:
            path = self.job_dir(job.id) / "job.json"
            path.write_text(job.model_dump_json(indent=2), encoding="utf-8")

    def delete(self, job_id: str) -> None:
        self.get(job_id)    # 404 if it does not exist
        shutil.rmtree(self.job_dir(job_id), ignore_errors=True)

    # ------------------------------------------------------------------ folders and paths
    def job_dir(self, job_id: str) -> Path:
        return self.root / job_id

    def context(self, job: Job) -> JobContext:
        """Build the JobContext that is given to a step's run()."""
        folder = self.job_dir(job.id)

        def full_path(f: UploadedFile | None) -> Path | None:
            return folder / f.stored_path if f else None

        return JobContext(
            job_id=job.id,
            study_name=job.study_name,
            job_dir=folder,
            inputs_dir=folder / "inputs",
            json_dir=folder / "json",
            scripts_dir=folder / "scripts",
            reports_dir=folder / "reports",
            outputs_dir=folder / "outputs",
            questionnaire_path=full_path(job.questionnaire),
            data_path=full_path(job.data),
            rules_path=full_path(job.rules),
            other_paths=[folder / f.stored_path for f in job.other_files],
        )

    # ------------------------------------------------------------------ step status
    #   not_started --(step runs)--> ready --(user clicks Next, API 27)--> done
    #   ready / done --(an earlier input changes)--> stale --(step runs again)--> ready
    def _stop_if_not_run(self, job: Job, step: StepName) -> None:
        """409 when the step has never run, or its results are out of date."""
        status = job.steps[step]
        if status == StepStatus.NOT_STARTED:
            raise ConflictError(f"{STEP_TITLES[step]} is not done yet. Please do it first.")
        if status == StepStatus.STALE:
            raise ConflictError(
                f"{STEP_TITLES[step]} is out of date because an earlier input changed. Please run it again first."
            )

    def require_step(self, job: Job, step: StepName) -> None:
        """Stop with 409 unless `step` is DONE (confirmed with Next). Call it with the PREVIOUS step."""
        self._stop_if_not_run(job, step)
        if job.steps[step] == StepStatus.READY:
            raise ConflictError(
                f"{STEP_TITLES[step]} is not confirmed yet. Please check it and click Next on that step first."
            )

    def require_output(self, job: Job, step: StepName) -> None:
        """Stop with 409 unless `step` has up-to-date results (READY or DONE). Used to show or download them."""
        self._stop_if_not_run(job, step)

    def mark_ready(self, job: Job, step: StepName) -> None:
        """The step just ran: its results are there, the user still has to click Next."""
        job.steps[step] = StepStatus.READY

    def complete_step(self, job: Job, step: StepName) -> None:
        """The user clicked Next on `step`: mark it DONE (409 if it cannot be done yet)."""
        index = STEP_ORDER.index(step)
        if index > 0:
            self.require_step(job, STEP_ORDER[index - 1])     # the step before must be confirmed first
        self._stop_if_not_run(job, step)
        job.steps[step] = StepStatus.DONE

    def mark_stale_from(self, job: Job, first_step: StepName) -> None:
        """Mark `first_step` and every later step as stale (only the ones that have results)."""
        start = STEP_ORDER.index(first_step)
        for step in STEP_ORDER[start:]:
            if job.steps[step] in (StepStatus.READY, StepStatus.DONE):
                job.steps[step] = StepStatus.STALE

    # ------------------------------------------------------------------ step 1 helpers
    def record_upload(self, job: Job, uploaded: UploadedFile) -> None:
        """Remember an uploaded file on the job and update the step statuses."""
        if uploaded.kind == FileKind.QUESTIONNAIRE:
            job.questionnaire = uploaded
        elif uploaded.kind == FileKind.DATA:
            job.data = uploaded
        elif uploaded.kind == FileKind.RULES:
            job.rules = uploaded
        else:
            # Same file name uploaded again: replace the old entry.
            job.other_files = [f for f in job.other_files if f.original_name != uploaded.original_name]
            job.other_files.append(uploaded)

        # A new upload makes steps 3-6 out of date.
        self.mark_stale_from(job, StepName.JSON)

        # Step 1 is ready once BOTH required files are there (done after the user clicks Next).
        if job.questionnaire and job.data and job.steps[StepName.UPLOAD] != StepStatus.DONE:
            self.mark_ready(job, StepName.UPLOAD)
