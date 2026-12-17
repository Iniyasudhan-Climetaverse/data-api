"""
The Job, and the JobContext given to each step.

A job = one study going through the 6 steps. It is saved as DATA_DIR/jobs/<job_id>/job.json.
"""
from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import STEP_ORDER, FileKind, StepName, StepStatus
from app.models.results import AmbiguityResult, CleaningResult, JsonResult, MappingResult, ValidationResult


class UploadedFile(BaseModel):
    """One file the user uploaded."""
    kind: FileKind
    original_name: str        # name on the user's computer
    stored_path: str          # where we saved it, relative to the job folder
    size_bytes: int
    uploaded_at: str
    summary: dict[str, str | int | float] = Field(default_factory=dict)   # what step 1 found, e.g. {"respondents": 300}
    warnings: list[str] = Field(default_factory=list)


def _all_not_started() -> dict[StepName, StepStatus]:
    return {step: StepStatus.NOT_STARTED for step in STEP_ORDER}


class Job(BaseModel):
    """Everything we remember about one job (saved as job.json)."""
    id: str
    study_name: str
    created_at: str
    steps: dict[StepName, StepStatus] = Field(default_factory=_all_not_started)

    # Step 1 - uploaded files
    questionnaire: UploadedFile | None = None
    data: UploadedFile | None = None
    rules: UploadedFile | None = None
    other_files: list[UploadedFile] = Field(default_factory=list)

    # Step 2 - questions (including the person's edits)
    mapping: MappingResult | None = None

    # Step 3 - JSON files
    json_result: JsonResult | None = None

    # Step 4 - validation script (+ the person's instructions for the LLM)
    validation_instructions: str = ""
    custom_checks: list["CustomCheck"] = Field(default_factory=list)   # checks the person added on Logic & R
    validation_result: ValidationResult | None = None

    # Step 5 - ambiguity list (made in the same call as step 4)
    ambiguity_result: AmbiguityResult | None = None

    # Step 6 - cleaning outputs (+ the person's instructions for the LLM)
    cleaning_instructions: str = ""
    cleaning_result: CleaningResult | None = None
    # Step 6 - the validation report from R (optional) and the action chosen for each problem in it
    cleaning_report: UploadedFile | None = None
    cleaning_issues: list["CleaningIssue"] = Field(default_factory=list)


CheckKind = Literal["valid_codes", "range", "not_empty", "asked_if", "must_be_true"]


class CustomCheckCreate(BaseModel):
    """Body of POST .../checks. One extra check for one question (metadata only, no respondent data).

        valid_codes   codes: the answers allowed          -> "Code not allowed"
        range         low / high: the allowed numbers     -> "Outside the range"
        not_empty     nothing to give                      -> "Blank but asked" (uses the question's base)
        asked_if      condition: who should be asked       -> "Blank but asked" / "Answered but not asked"
        must_be_true  condition: must hold for those asked -> "Rule not met"
    `variable` = one data variable of the question; blank = every variable of the question.
    `condition` is R written with data variable names, e.g. Q2 <= Q1."""
    question_id: str
    kind: CheckKind
    variable: str = ""
    codes: list[float | int | str] = Field(default_factory=list, max_length=200)
    low: float | None = None
    high: float | None = None
    condition: str = Field("", max_length=500)
    note: str = Field("", max_length=120)


class CustomCheck(CustomCheckCreate):
    id: str


class CleaningIssue(BaseModel):
    """One problem from the validation report (e.g. Q2 · Answered but not asked) and what to do about it."""
    key: str                       # "question|variable|issue", unique in the report
    question_id: str
    variable: str                  # one variable, or "Q3_1..Q3_5" for a multi-choice question
    issue: str                     # as written by validation.R
    cases: int                     # number of respondents with this problem
    choices: list[str]             # actions that make sense here (first = default)
    action: str                    # the action chosen


class CleaningActions(BaseModel):
    """Body of PUT .../cleaning/actions: {"actions": {"<key>": "<action>", ...}}. Send only what changes."""
    actions: dict[str, str] = Field(default_factory=dict)


Job.model_rebuild()


class JobCreate(BaseModel):
    """Body of POST /api/jobs"""
    study_name: str = "STUDY"


class Instructions(BaseModel):
    """Body of PUT .../validation/instructions and .../cleaning/instructions.
    Free text for the LLM, e.g. "Treat 98 and 99 as refused"."""
    text: str = Field("", max_length=20000)


class JobContext(BaseModel):
    """
    What a step's run() gets: the job's folders and file paths.

    A step reads its inputs from here and writes its output files into the right folder.
    It does NOT get the Job object, so a step can never change job status by mistake.
    """
    job_id: str
    study_name: str

    # folders inside DATA_DIR/jobs/<job_id>/
    job_dir: Path
    inputs_dir: Path      # uploaded files
    json_dir: Path        # step 3 output
    scripts_dir: Path     # step 4 and 6 R scripts
    reports_dir: Path     # step 5 and 6 .xlsx files
    outputs_dir: Path     # step 6 cleaned .sav

    # uploaded files (None when not uploaded)
    questionnaire_path: Path | None = None
    data_path: Path | None = None
    rules_path: Path | None = None
    other_paths: list[Path] = Field(default_factory=list)
