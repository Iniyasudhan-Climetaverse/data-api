"""
All fixed lists of values (enums) in one place.

Kept in their own file so every other model file can import them without import loops.
"""
from __future__ import annotations

from enum import Enum


# --------------------------------------------------------------------------- steps
class StepName(str, Enum):
    """The 6 steps, in order. Each step needs the one before it."""
    UPLOAD = "upload"            # step 1
    MAPPING = "mapping"          # step 2
    JSON = "json"                # step 3
    VALIDATION = "validation"    # step 4
    AMBIGUITY = "ambiguity"      # step 5
    CLEANING = "cleaning"        # step 6


# Same order as above. Used to find "all later steps".
STEP_ORDER: list[StepName] = list(StepName)

# Names used in messages, e.g. "Step 3 (Create JSON) is not done yet."
STEP_TITLES: dict[StepName, str] = {
    StepName.UPLOAD: "Step 1 (Upload files)",
    StepName.MAPPING: "Step 2 (Check questions)",
    StepName.JSON: "Step 3 (Create JSON)",
    StepName.VALIDATION: "Step 4 (Data validation)",
    StepName.AMBIGUITY: "Step 5 (Ambiguity list)",
    StepName.CLEANING: "Step 6 (Data cleaning)",
}


class StepStatus(str, Enum):
    NOT_STARTED = "not_started"   # never run
    READY = "ready"               # run, results are there, waiting for the user to click "Next" (API 27)
    DONE = "done"                 # the user clicked "Next": confirmed and up to date
    STALE = "stale"               # was done, but an earlier input changed: run it again


# --------------------------------------------------------------------------- files
class FileKind(str, Enum):
    """The 4 kinds of file a user can upload in step 1."""
    QUESTIONNAIRE = "questionnaire"   # .docx  required
    DATA = "data"                     # .sav   required
    RULES = "rules"                   # .xlsx  optional
    OTHER = "other"                   # .sav / .csv  optional, can be several


# --------------------------------------------------------------------------- questions
class QuestionType(str, Enum):
    """Question types used in step 2."""
    SR = "SR"              # single response (one answer)
    MR = "MR"              # multi response (tick all that apply), one variable per option
    NUM = "NUM"            # number
    OE = "OE"              # open end (free text)
    GRID = "GRID"          # several statements, one answer each
    GRID_MR = "GRID_MR"    # several statements, many answers each
    DISPLAY = "DISPLAY"    # text shown only, no answer (no data variables)
    UNKNOWN = "UNKNOWN"    # the script could not decide: a person must set it


# --------------------------------------------------------------------------- step 3 files
class JsonKind(str, Enum):
    """The 2 JSON files made in step 3. The value is also the file name: <value>.json"""
    QUESTIONNAIRE = "questionnaire"     # questionnaire.json
    SAV_METADATA = "sav_metadata"       # sav_metadata.json
