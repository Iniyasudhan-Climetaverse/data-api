"""
ALL API ENDPOINTS LIVE IN THIS ONE FILE.

Search for "===== API" to jump between endpoints. docs/API_USAGE.md uses the same numbers.

Every endpoint follows the same 5 lines of work:

    1. load the job                  job = ctx.store.get(job_id)
    2. check the previous step       ctx.store.require_step(job, StepName.<PREVIOUS>)   -> 409 if not done
    3. run the step                  result = <step>.run(ctx.store.context(job), ...)
    4. save                          ctx.store.mark_ready(...); ctx.store.save(job)
    5. return the result

A step that ran is only "ready". It becomes "done" when the user clicks Next (API 27).
Showing or downloading a step's own results needs require_output() (ready or done).

Routes NEVER import step classes. They only call steps.<step>.run(...).
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path

from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse

from app.config import Settings
from app.core.errors import BadRequestError, NotFoundError
from app.models.enums import FileKind, JsonKind, StepName
from app.models.job import CleaningActions, CleaningIssue, CustomCheck, CustomCheckCreate, Instructions, Job, JobCreate, UploadedFile
from app.models.question import Question, QuestionUpdate
from app.models.results import (
    AmbiguityResult, CleaningResult, JsonResult, MappingResult, UploadResult, ValidationResult, VariableInfo,
)
from app.services.jobs import JobStore, now_text
from app.services.llm_input import build_llm_input
from app.services.uploads import clean_file_name, save_upload
from app.services.validation_report import choices_for, read_report
from app.services.r_check import check_r, names_used, unsafe_calls
from app.services.sav_reader import read_metadata
from app.steps import ambiguity, cleaning, json_builder, mapping, upload, validation


class ApiContext:
    """Objects shared by all endpoints. Created once in main.py."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.store = JobStore(settings)


def build_router(ctx: ApiContext) -> APIRouter:
    r = APIRouter(prefix="/api")

    # ---------------------------------------------------------------- shared helpers for "copy" and "download"
    def _text_of(path: Path) -> PlainTextResponse:
        """A "copy" endpoint: the file's text as plain text."""
        if not path.is_file():
            raise NotFoundError(f"The file '{path.name}' is missing. Please run that step again.")
        return PlainTextResponse(path.read_text(encoding="utf-8"))

    def _download(path: Path, download_name: str) -> FileResponse:
        """A "download" endpoint: the file itself, saved as `download_name` in the browser."""
        if not path.is_file():
            raise NotFoundError(f"The file '{path.name}' is missing. Please run that step again.")
        return FileResponse(path, filename=download_name)

    # ---------------------------------------------------------------- shared helper for step 1
    async def _upload_file(job: Job, kind: FileKind, file: UploadFile,
                           stored_path: str, allowed_extensions: list[str]) -> UploadResult:
        """Save one file, run step 1 on it, remember it on the job. Used by APIs 5-8."""
        dest = ctx.store.job_dir(job.id) / stored_path
        size = await save_upload(file, dest, allowed_extensions, ctx.settings.max_upload_bytes)
        original_name = file.filename or dest.name

        result = upload.run(ctx.store.context(job), kind, dest, original_name)

        ctx.store.record_upload(job, UploadedFile(
            kind=kind, original_name=original_name, stored_path=stored_path,
            size_bytes=size, uploaded_at=now_text(),
            summary=result.summary, warnings=result.warnings,
        ))

        # Step 2 runs on its own when the questionnaire or the data file arrives
        # and both are there. Uploading one of them again re-runs it (manual edits are lost).
        if kind in (FileKind.QUESTIONNAIRE, FileKind.DATA) and job.questionnaire and job.data:
            _run_mapping(job)
        return result

    # ---------------------------------------------------------------- shared helpers for step 2
    def _run_mapping(job: Job) -> None:
        ctx.store.require_output(job, StepName.UPLOAD)
        job.mapping = mapping.run(ctx.store.context(job))
        ctx.store.mark_ready(job, StepName.MAPPING)
        ctx.store.mark_stale_from(job, StepName.JSON)

    def _questions_of(job: Job) -> MappingResult:
        """The job's questions. 409 when step 2 has not run yet."""
        ctx.store.require_output(job, StepName.UPLOAD)
        ctx.store.require_output(job, StepName.MAPPING)
        return job.mapping

    def _find_question(job: Job, question_id: str) -> Question:
        for q in _questions_of(job).questions:
            if q.id == question_id:
                return q
        raise NotFoundError(f"Question '{question_id}' was not found in this job.")

    # ===== API 1: HEALTH =====================================================
    @r.get("/health", tags=["System"])
    def health() -> dict:
        """Is the server running?"""
        return {"status": "ok"}

    # ===== API 2: CREATE JOB =================================================
    @r.post("/jobs", response_model=Job, tags=["Jobs"])
    def create_job(body: JobCreate) -> Job:
        """Start a new job. Body: {"study_name": "DEMO"}"""
        name = clean_file_name(body.study_name.strip()) if body.study_name.strip() else "STUDY"
        return ctx.store.create(name)

    # ===== API 3: GET JOB (with the status of each step) =====================
    @r.get("/jobs/{job_id}", response_model=Job, tags=["Jobs"])
    def get_job(job_id: str) -> Job:
        """The full job: status of each step, uploaded files, ..."""
        return ctx.store.get(job_id)

    # ===== API 4: DELETE JOB =================================================
    @r.delete("/jobs/{job_id}", tags=["Jobs"])
    def delete_job(job_id: str) -> dict:
        """Delete the job and all its files."""
        ctx.store.delete(job_id)
        return {"deleted": job_id}

    # ===== API 5: UPLOAD QUESTIONNAIRE (.docx, required) =====================
    @r.post("/jobs/{job_id}/files/questionnaire", response_model=UploadResult, tags=["Step 1 - Upload"])
    async def upload_questionnaire(job_id: str, file: UploadFile = File(...)) -> UploadResult:
        job = ctx.store.get(job_id)
        result = await _upload_file(job, FileKind.QUESTIONNAIRE, file, "inputs/questionnaire.docx", [".docx"])
        ctx.store.save(job)
        return result

    # ===== API 6: UPLOAD DATA FILE (.sav, required) ==========================
    @r.post("/jobs/{job_id}/files/data", response_model=UploadResult, tags=["Step 1 - Upload"])
    async def upload_data(job_id: str, file: UploadFile = File(...)) -> UploadResult:
        job = ctx.store.get(job_id)
        result = await _upload_file(job, FileKind.DATA, file, "inputs/data.sav", [".sav"])
        ctx.store.save(job)
        return result

    # ===== API 7: UPLOAD VALIDATION RULES (.xlsx, optional) ==================
    @r.post("/jobs/{job_id}/files/rules", response_model=UploadResult, tags=["Step 1 - Upload"])
    async def upload_rules(job_id: str, file: UploadFile = File(...)) -> UploadResult:
        job = ctx.store.get(job_id)
        result = await _upload_file(job, FileKind.RULES, file, "inputs/rules.xlsx", [".xlsx"])
        ctx.store.save(job)
        return result

    # ===== API 8: UPLOAD OTHER SOURCE FILES (.sav / .csv, optional, several) =
    @r.post("/jobs/{job_id}/files/other", response_model=list[UploadResult], tags=["Step 1 - Upload"])
    async def upload_other(job_id: str, files: list[UploadFile] = File(...)) -> list[UploadResult]:
        job = ctx.store.get(job_id)
        results = []
        for f in files:
            stored_path = f"inputs/other/{clean_file_name(f.filename or '')}"
            results.append(await _upload_file(job, FileKind.OTHER, f, stored_path, [".sav", ".csv"]))
        ctx.store.save(job)
        return results

    # ===== API 9: LIST QUESTIONS =============================================
    @r.get("/jobs/{job_id}/questions", response_model=MappingResult, tags=["Step 2 - Check questions"])
    def list_questions(job_id: str) -> MappingResult:
        """All questions with type, variables and base (including a person's edits)."""
        job = ctx.store.get(job_id)
        return _questions_of(job)

    # ===== API 30: LIST THE DATA FILE'S VARIABLES (for the variable picker) ====
    @r.get("/jobs/{job_id}/variables", response_model=list[VariableInfo], tags=["Step 2 - Check questions"])
    def list_variables(job_id: str) -> list[VariableInfo]:
        """Every variable of the uploaded .sav: name, label and the questions using it. Metadata only."""
        job = ctx.store.get(job_id)
        data_path = ctx.store.context(job).data_path
        if data_path is None or not data_path.exists():
            raise BadRequestError("Upload the data file first.")
        used: dict[str, list[str]] = {}
        for q in (job.mapping.questions if job.mapping else []):
            for name in q.variables:
                used.setdefault(name, []).append(q.id)
        return [VariableInfo(name=v.name, label=v.label or "", used_by=used.get(v.name, []))
                for v in read_metadata(data_path).variables]

    # ===== API 10: GET ONE QUESTION ==========================================
    @r.get("/jobs/{job_id}/questions/{question_id}", response_model=Question, tags=["Step 2 - Check questions"])
    def get_question(job_id: str, question_id: str) -> Question:
        job = ctx.store.get(job_id)
        return _find_question(job, question_id)

    # ===== API 11: UPDATE ONE QUESTION (type, variables, base) ===============
    @r.patch("/jobs/{job_id}/questions/{question_id}", response_model=Question, tags=["Step 2 - Check questions"])
    def update_question(job_id: str, question_id: str, body: QuestionUpdate) -> Question:
        """Send only the fields to change, e.g. {"type": "OE", "variables": ["Q11"]}."""
        job = ctx.store.get(job_id)
        question = _find_question(job, question_id)

        if body.type is not None:
            question.type = body.type
        if body.variables is not None:
            names = [v.strip() for v in body.variables]
            if any(not name for name in names):
                raise BadRequestError("A variable name cannot be empty.")
            question.variables = list(dict.fromkeys(names))     # drop repeats, keep order
        if body.base is not None:
            if not body.base.strip():
                raise BadRequestError("The base cannot be empty. Use ALL for everyone.")
            question.base = body.base.strip()

        question.edited = True
        # Steps 3-6 must run again. Step 2 keeps its status: questions are also edited
        # on the Logic & R tab, after step 2 was confirmed.
        ctx.store.mark_stale_from(job, StepName.JSON)
        ctx.store.save(job)
        return question

    # ===== API 12: CREATE JSON ===============================================
    @r.post("/jobs/{job_id}/json", response_model=JsonResult, tags=["Step 3 - Create JSON"])
    def create_json(job_id: str) -> JsonResult:
        """Write questionnaire.json and sav_metadata.json from the reviewed questions."""
        job = ctx.store.get(job_id)
        ctx.store.require_step(job, StepName.MAPPING)

        result = json_builder.run(ctx.store.context(job), job.mapping.questions)

        job.json_result = result
        ctx.store.mark_ready(job, StepName.JSON)
        ctx.store.mark_stale_from(job, StepName.VALIDATION)      # steps 4-6 must run again
        ctx.store.save(job)
        return result

    # ===== API 13: GET JSON AS TEXT (copy) ===================================
    @r.get("/jobs/{job_id}/json/{kind}/text", response_class=PlainTextResponse, tags=["Step 3 - Create JSON"])
    def get_json_text(job_id: str, kind: JsonKind) -> PlainTextResponse:
        """kind = questionnaire or sav_metadata"""
        job = ctx.store.get(job_id)
        ctx.store.require_output(job, StepName.JSON)
        return _text_of(ctx.store.context(job).json_dir / f"{kind.value}.json")

    # ===== API 14: DOWNLOAD JSON =============================================
    @r.get("/jobs/{job_id}/json/{kind}/download", response_class=FileResponse, tags=["Step 3 - Create JSON"])
    def download_json(job_id: str, kind: JsonKind) -> FileResponse:
        """kind = questionnaire or sav_metadata. Saved as <study>_<kind>.json"""
        job = ctx.store.get(job_id)
        ctx.store.require_output(job, StepName.JSON)
        return _download(ctx.store.context(job).json_dir / f"{kind.value}.json", f"{job.study_name}_{kind.value}.json")

    # ===== API 31: ADD A CHECK TO A QUESTION (Logic & R) ====================
    @r.post("/jobs/{job_id}/checks", response_model=CustomCheck, tags=["Step 4 - Data validation"])
    def add_check(job_id: str, body: CustomCheckCreate) -> CustomCheck:
        """One extra check for one question. Written into validation.R the next time it is generated."""
        job = ctx.store.get(job_id)
        question = _find_question(job, body.question_id)
        if body.variable and body.variable not in question.variables:
            raise BadRequestError(f"{body.variable} is not a variable of {question.id}.")
        if body.kind == "valid_codes" and not body.codes:
            raise BadRequestError("Give at least one allowed code.")
        if body.kind == "range" and (body.low is None or body.high is None or body.low > body.high):
            raise BadRequestError("Give a range, lowest number first.")
        if body.kind in ("asked_if", "must_be_true"):
            condition = body.condition.strip()
            if not condition:
                raise BadRequestError("Write the condition, e.g. Q2 <= Q1.")
            problems = check_r(condition)
            if problems:
                raise BadRequestError(f"The condition is not valid R: {problems[0]}.")
            if unsafe_calls(condition):
                raise BadRequestError(f"The condition cannot use {', '.join(unsafe_calls(condition))}.")
            if job.data:
                known = set(read_metadata(ctx.store.context(job).data_path).names())     # names only
                unknown = sorted(n for n in names_used(condition) - known if n not in ("TRUE", "FALSE", "NA"))
                if unknown:
                    raise BadRequestError(f"Not in the data file: {', '.join(unknown)}.")
        check = CustomCheck(id=uuid.uuid4().hex[:8], **body.model_dump())
        job.custom_checks.append(check)
        ctx.store.mark_stale_from(job, StepName.VALIDATION)      # steps 4-6 must run again
        ctx.store.save(job)
        return check

    # ===== API 32: REMOVE A CHECK ============================================
    @r.delete("/jobs/{job_id}/checks/{check_id}", tags=["Step 4 - Data validation"])
    def remove_check(job_id: str, check_id: str) -> dict:
        job = ctx.store.get(job_id)
        if not any(c.id == check_id for c in job.custom_checks):
            raise NotFoundError("This check was not found.")
        job.custom_checks = [c for c in job.custom_checks if c.id != check_id]
        ctx.store.mark_stale_from(job, StepName.VALIDATION)
        ctx.store.save(job)
        return {"removed": check_id}

    # ===== API 15: SAVE VALIDATION INSTRUCTIONS (optional text for the LLM) ==
    @r.put("/jobs/{job_id}/validation/instructions", response_model=Instructions, tags=["Step 4 - Data validation"])
    def save_validation_instructions(job_id: str, body: Instructions) -> Instructions:
        """Body: {"text": "..."}. Send {"text": ""} to clear. Used the next time validation.R is generated."""
        job = ctx.store.get(job_id)
        job.validation_instructions = body.text
        ctx.store.mark_stale_from(job, StepName.VALIDATION)      # steps 4-6 must run again
        ctx.store.save(job)
        return Instructions(text=job.validation_instructions)

    # ===== API 16: GENERATE validation.R (+ step 5 ambiguity list) ===========
    @r.post("/jobs/{job_id}/validation/generate", response_model=ValidationResult, tags=["Step 4 - Data validation"])
    def generate_validation(job_id: str) -> ValidationResult:
        """Write validation.R, then the ambiguity list (step 5) in the same call."""
        job = ctx.store.get(job_id)
        ctx.store.require_step(job, StepName.JSON)
        job_ctx = ctx.store.context(job)
        llm_input = build_llm_input(job_ctx)       # questions + labels only, never respondent data

        result = validation.run(job_ctx, llm_input, job.validation_instructions, job.custom_checks)
        job.validation_result = result
        ctx.store.mark_ready(job, StepName.VALIDATION)

        job.ambiguity_result = ambiguity.run(job_ctx, llm_input, result)
        ctx.store.mark_ready(job, StepName.AMBIGUITY)

        ctx.store.mark_stale_from(job, StepName.CLEANING)        # step 6 must run again
        ctx.store.save(job)
        return result

    # ===== API 17: GET validation.R AS TEXT (copy) ===========================
    @r.get("/jobs/{job_id}/validation/script/text", response_class=PlainTextResponse, tags=["Step 4 - Data validation"])
    def get_validation_script_text(job_id: str) -> PlainTextResponse:
        job = ctx.store.get(job_id)
        ctx.store.require_output(job, StepName.VALIDATION)
        return _text_of(ctx.store.context(job).scripts_dir / job.validation_result.script.name)

    # ===== API 18: DOWNLOAD validation.R =====================================
    @r.get("/jobs/{job_id}/validation/script/download", response_class=FileResponse, tags=["Step 4 - Data validation"])
    def download_validation_script(job_id: str) -> FileResponse:
        """Saved as <study>_validation.R"""
        job = ctx.store.get(job_id)
        ctx.store.require_output(job, StepName.VALIDATION)
        path = ctx.store.context(job).scripts_dir / job.validation_result.script.name
        return _download(path, f"{job.study_name}_validation.R")

    # ===== API 19: GET AMBIGUITY LIST ========================================
    @r.get("/jobs/{job_id}/ambiguities", response_model=AmbiguityResult, tags=["Step 5 - Ambiguity list"])
    def get_ambiguities(job_id: str) -> AmbiguityResult:
        """Questions the validation script could not decide. Made by API 16."""
        job = ctx.store.get(job_id)
        ctx.store.require_output(job, StepName.AMBIGUITY)
        return job.ambiguity_result

    # ===== API 20: DOWNLOAD ambiguities.xlsx =================================
    @r.get("/jobs/{job_id}/ambiguities/download", response_class=FileResponse, tags=["Step 5 - Ambiguity list"])
    def download_ambiguities(job_id: str) -> FileResponse:
        """Saved as <study>_ambiguities.xlsx"""
        job = ctx.store.get(job_id)
        ctx.store.require_output(job, StepName.AMBIGUITY)
        path = ctx.store.context(job).reports_dir / job.ambiguity_result.report.name
        return _download(path, f"{job.study_name}_ambiguities.xlsx")

    # ---------------------------------------------------------------- shared helper for step 6
    def _cleaned_job(job_id: str) -> Job:
        """Load a job whose step 6 outputs exist and are up to date (else 409)."""
        job = ctx.store.get(job_id)
        ctx.store.require_output(job, StepName.CLEANING)
        return job

    # ===== API 21: SAVE CLEANING INSTRUCTIONS (optional text for the LLM) ====
    @r.put("/jobs/{job_id}/cleaning/instructions", response_model=Instructions, tags=["Step 6 - Data cleaning"])
    def save_cleaning_instructions(job_id: str, body: Instructions) -> Instructions:
        """Body: {"text": "..."}. Send {"text": ""} to clear. Used the next time cleaning runs."""
        job = ctx.store.get(job_id)
        job.cleaning_instructions = body.text
        ctx.store.mark_stale_from(job, StepName.CLEANING)        # step 6 must run again
        ctx.store.save(job)
        return Instructions(text=job.cleaning_instructions)

    # ===== API 22: GENERATE CLEANING OUTPUTS =================================
    @r.post("/jobs/{job_id}/cleaning/generate", response_model=CleaningResult, tags=["Step 6 - Data cleaning"])
    def generate_cleaning(job_id: str) -> CleaningResult:
        """Write cleaning.R, the cleaning report .xlsx and the cleaned .sav."""
        job = ctx.store.get(job_id)
        ctx.store.require_step(job, StepName.VALIDATION)
        ctx.store.require_step(job, StepName.AMBIGUITY)
        job_ctx = ctx.store.context(job)
        llm_input = build_llm_input(job_ctx)       # questions + labels only, never respondent data

        result = cleaning.run(job_ctx, llm_input, job.cleaning_instructions, job.ambiguity_result)

        job.cleaning_result = result
        ctx.store.mark_ready(job, StepName.CLEANING)
        ctx.store.save(job)
        return result

    # ===== API 23: GET cleaning.R AS TEXT (copy) =============================
    @r.get("/jobs/{job_id}/cleaning/script/text", response_class=PlainTextResponse, tags=["Step 6 - Data cleaning"])
    def get_cleaning_script_text(job_id: str) -> PlainTextResponse:
        job = _cleaned_job(job_id)
        return _text_of(ctx.store.context(job).scripts_dir / job.cleaning_result.script.name)

    # ===== API 24: DOWNLOAD cleaning.R =======================================
    @r.get("/jobs/{job_id}/cleaning/script/download", response_class=FileResponse, tags=["Step 6 - Data cleaning"])
    def download_cleaning_script(job_id: str) -> FileResponse:
        """Saved as <study>_cleaning.R"""
        job = _cleaned_job(job_id)
        path = ctx.store.context(job).scripts_dir / job.cleaning_result.script.name
        return _download(path, f"{job.study_name}_cleaning.R")

    # ===== API 25: DOWNLOAD CLEANING REPORT (.xlsx) ==========================
    @r.get("/jobs/{job_id}/cleaning/report/download", response_class=FileResponse, tags=["Step 6 - Data cleaning"])
    def download_cleaning_report(job_id: str) -> FileResponse:
        """Saved as <study>_cleaning_report.xlsx"""
        job = _cleaned_job(job_id)
        path = ctx.store.context(job).reports_dir / job.cleaning_result.report.name
        return _download(path, f"{job.study_name}_cleaning_report.xlsx")

    # ===== API 26: DOWNLOAD CLEANED DATA (.sav) ==============================
    @r.get("/jobs/{job_id}/cleaning/data/download", response_class=FileResponse, tags=["Step 6 - Data cleaning"])
    def download_cleaned_data(job_id: str) -> FileResponse:
        """Saved as <study>_cleaned.sav"""
        job = _cleaned_job(job_id)
        path = ctx.store.context(job).outputs_dir / job.cleaning_result.cleaned_data.name
        return _download(path, f"{job.study_name}_cleaned.sav")

    # ===== API 27: COMPLETE A STEP (the user clicked "Next") =================
    @r.post("/jobs/{job_id}/steps/{step}/complete", response_model=Job, tags=["Jobs"])
    def complete_step(job_id: str, step: StepName) -> Job:
        """step = upload, mapping, json, validation, ambiguity or cleaning.
        Marks the step "done". 409 if it has not run, is out of date, or the step before is not done."""
        job = ctx.store.get(job_id)
        ctx.store.complete_step(job, step)
        ctx.store.save(job)
        return job

    # ---------------------------------------------------------------- shared helper for APIs 28-29
    def _issues_file(job: Job) -> Path:
        """inputs/cleaning_issues.json: every problem of the validation report WITH its respondent ids
        and the chosen action. Read by the cleaning step. Stays on the server, never goes to the AI."""
        return ctx.store.job_dir(job.id) / "inputs" / "cleaning_issues.json"

    # ===== API 28: UPLOAD THE VALIDATION REPORT (.xlsx from validation.R) =====
    @r.post("/jobs/{job_id}/cleaning/report", response_model=Job, tags=["Step 6 - Data cleaning"])
    async def upload_validation_report(job_id: str, file: UploadFile = File(...)) -> Job:
        """The report validation.R wrote in R. Its problems become the cleaning actions (API 29).
        Needs steps 4 and 5 done. Makes step 6 out of date."""
        job = ctx.store.get(job_id)
        ctx.store.require_step(job, StepName.VALIDATION)
        ctx.store.require_step(job, StepName.AMBIGUITY)
        dest = ctx.store.job_dir(job.id) / "inputs" / "validation_report.xlsx"
        size = await save_upload(file, dest, [".xlsx"], ctx.settings.max_upload_bytes)

        groups = read_report(dest)                               # 400 if it is not a validation report
        questions = {q.id: q for q in (job.mapping.questions if job.mapping else [])}
        issues = []
        for g in groups:
            choices = choices_for(g["issue"], questions.get(g["question_id"]))
            issues.append(CleaningIssue(key=g["key"], question_id=g["question_id"], variable=g["variable"],
                                        issue=g["issue"], cases=len(g["ids"]), choices=choices, action=choices[0]))
            g["action"] = choices[0]
        _issues_file(job).write_text(json.dumps(groups, ensure_ascii=False), encoding="utf-8")

        job.cleaning_report = UploadedFile(
            kind=FileKind.OTHER, original_name=file.filename or dest.name, stored_path="inputs/validation_report.xlsx",
            size_bytes=size, uploaded_at=now_text(),
            summary={"problems": sum(i.cases for i in issues), "groups": len(issues),
                     "questions": len({i.question_id for i in issues})},
        )
        job.cleaning_issues = issues
        ctx.store.mark_stale_from(job, StepName.CLEANING)        # step 6 must run again
        ctx.store.save(job)
        return job

    # ===== API 29: CHOOSE THE CLEANING ACTION PER PROBLEM =====================
    @r.put("/jobs/{job_id}/cleaning/actions", response_model=Job, tags=["Step 6 - Data cleaning"])
    def save_cleaning_actions(job_id: str, body: CleaningActions) -> Job:
        """Body: {"actions": {"Q2|Q2|Answered but not asked": "Keep as it is"}}. Only actions offered in
        `choices` are accepted. Makes step 6 out of date."""
        job = ctx.store.get(job_id)
        if not job.cleaning_issues:
            raise BadRequestError("Upload the validation report first (Data cleaning · Files).")
        by_key = {i.key: i for i in job.cleaning_issues}
        for key, action in body.actions.items():
            issue = by_key.get(key)
            if issue is None:
                raise NotFoundError(f"The problem '{key}' is not in the validation report.")
            if action not in issue.choices:
                raise BadRequestError(f"'{action}' is not an action for '{issue.issue}'. Choose one of: {', '.join(issue.choices)}.")
            issue.action = action
        stored = json.loads(_issues_file(job).read_text(encoding="utf-8"))
        for g in stored:
            if g["key"] in by_key:
                g["action"] = by_key[g["key"]].action
        _issues_file(job).write_text(json.dumps(stored, ensure_ascii=False), encoding="utf-8")
        ctx.store.mark_stale_from(job, StepName.CLEANING)
        ctx.store.save(job)
        return job

    return r
