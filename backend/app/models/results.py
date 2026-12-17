"""
One Result model per step. A step's run() ALWAYS returns its Result model.

These shapes are fixed: the routes and the future UI depend on them.
When the real class is pasted into a step file, run() must still return the same model.

placeholder=True means the data came from the Dummy class, not the real logic.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.enums import FileKind
from app.models.question import Question


# ===== SHARED ============================================================
class OutputFile(BaseModel):
    """One file a step wrote (name inside its folder + size)."""
    name: str
    size_bytes: int


# ===== STEP 1: UPLOAD =====================================================
class UploadResult(BaseModel):
    """What step 1 says about one uploaded file."""
    job_id: str
    kind: FileKind
    file_name: str                 # name on the user's computer
    size_bytes: int
    summary: dict[str, str | int | float] = Field(default_factory=dict)   # e.g. {"variables": 58}
    warnings: list[str] = Field(default_factory=list)
    placeholder: bool = False


# ===== STEP 2: MAPPING ====================================================
class MappingResult(BaseModel):
    """All questions found in the questionnaire, with type, variables and base."""
    job_id: str
    questions: list[Question] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)       # warnings about the whole file
    placeholder: bool = False


class VariableInfo(BaseModel):
    """One variable of the data file, for the Mapping page's variable picker. No answers."""
    name: str
    label: str = ""
    used_by: list[str] = Field(default_factory=list)       # ids of the questions that use it now


# ===== STEP 3: CREATE JSON ================================================
class JsonResult(BaseModel):
    """
    The 2 JSON files made from the reviewed questions and the data file's metadata.
    They hold questions, variable names and labels only. NEVER respondent answers.
    """
    job_id: str
    files: list[OutputFile] = Field(default_factory=list)   # questionnaire.json, sav_metadata.json
    question_count: int = 0
    variable_count: int = 0
    warnings: list[str] = Field(default_factory=list)
    placeholder: bool = False


# ===== STEP 4: DATA VALIDATION ============================================
class UnclearItem(BaseModel):
    """A question the validation script could not decide on its own (goes to step 5)."""
    question_id: str
    reason: str


class ValidationResult(BaseModel):
    """validation.R, written into scripts/."""
    job_id: str
    script: OutputFile                                  # validation.R
    sections: int = 0                                   # number of question sections in the script
    used_instructions: bool = False                     # True when the person's instructions were used
    unclear: list[UnclearItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    placeholder: bool = False


# ===== STEP 5: AMBIGUITY LIST =============================================
class AmbiguityItem(BaseModel):
    """One row of ambiguities.xlsx: a question a person must decide on."""
    question_id: str
    question_text: str = ""
    issue: str                       # what is unclear
    suggestion: str = ""             # what the script did / suggests
    decision: str = ""               # left blank for the person to fill in


class AmbiguityResult(BaseModel):
    """ambiguities.xlsx, written into reports/."""
    job_id: str
    items: list[AmbiguityItem] = Field(default_factory=list)
    report: OutputFile                                  # ambiguities.xlsx
    placeholder: bool = False


# ===== STEP 6: DATA CLEANING ==============================================
class CleaningChange(BaseModel):
    """One cleaning action, e.g. "blank Q2 for respondents not in its base"."""
    question_id: str
    variable: str
    action: str
    cases_affected: int = 0


class CleaningResult(BaseModel):
    """cleaning.R (scripts/), cleaning report .xlsx (reports/) and cleaned .sav (outputs/)."""
    job_id: str
    script: OutputFile                                  # cleaning.R
    report: OutputFile                                  # cleaning_report.xlsx
    cleaned_data: OutputFile                            # cleaned.sav
    changes: list[CleaningChange] = Field(default_factory=list)
    used_instructions: bool = False
    warnings: list[str] = Field(default_factory=list)
    placeholder: bool = False
