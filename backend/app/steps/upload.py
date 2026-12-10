"""
STEP 1 - UPLOAD FILES

The route has already saved the file to disk and checked its type and size.
This step looks inside the file and returns a short summary for the user.

    Input : job (JobContext), kind (questionnaire / data / rules / other), path of the saved file,
            original file name
    Output: UploadResult
"""
from __future__ import annotations

from pathlib import Path

from app.models.enums import FileKind
from app.models.job import JobContext
from app.models.results import UploadResult


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class DummyUpload:
    """
    PLACEHOLDER. Does not open the file. Returns a sample summary that looks like
    what the real class should return for the DEMO study.
    """

    def check(self, kind: str, path: Path) -> dict:
        if kind == "questionnaire":
            return {
                "summary": {"questions_found": 14, "sections": 3},
                "warnings": ["Q11: no question type tag found (sample warning)"],
            }
        if kind == "data":
            return {
                "summary": {"variables": 58, "respondents": 300},
                "warnings": [],
            }
        if kind == "rules":
            return {
                "summary": {"rules_found": 6},
                "warnings": [],
            }
        # kind == "other"
        return {
            "summary": {"columns": 3, "rows": 300},
            "warnings": [],
        }
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext, kind: FileKind, path: Path, original_name: str) -> UploadResult:
    """The ONLY function the routes call for step 1. Keep its name, inputs and output."""
    output = DummyUpload().check(kind.value, path)   # later: call the real class here

    return UploadResult(
        job_id=job.job_id,
        kind=kind,
        file_name=original_name,
        size_bytes=path.stat().st_size,
        summary=output["summary"],
        warnings=output["warnings"],
        placeholder=True,                             # later: False
    )
