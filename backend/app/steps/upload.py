"""
STEP 1 - UPLOAD FILES

The route has already saved the file to disk and checked its type, size and signature.
This step opens the file and returns a short summary for the user, plus warnings.
It works for any questionnaire and any data file: nothing here is written for one study.

    Input : job (JobContext), kind (questionnaire / data / rules / other), path of the saved file,
            original file name
    Output: UploadResult

The data file is read for its METADATA only (variable names, labels, number of cases):
never the answers.
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

from openpyxl import load_workbook

from app.core.errors import BadRequestError
from app.models.enums import FileKind
from app.models.job import JobContext
from app.models.results import UploadResult
from app.services.docx_reader import read_lines
from app.services.questionnaire_parser import parse_questionnaire
from app.services.sav_reader import read_metadata

# Variable names that usually hold personal details. Only used for a reminder to the user.
PERSONAL_NAME_RE = re.compile(r"e-?mail|phone|address|first_?name|last_?name|surname|\bdob\b|birth", re.IGNORECASE)


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class FileChecker:
    """Opens one uploaded file and describes it in a few numbers and warnings."""

    def check(self, kind: str, path: Path, data_path: Path | None) -> dict:
        if kind == "questionnaire":
            return self.questionnaire(path, data_path)
        if kind == "data":
            return self.data(path)
        if kind == "rules":
            return self.rules(path)
        return self.other(path)

    # ---------------------------------------------------------------- questionnaire (.docx)
    def questionnaire(self, path: Path, data_path: Path | None) -> dict:
        lines = read_lines(path)
        # When the data file is already there, its variable names help to find the question ids.
        names = read_metadata(data_path).names() if data_path and data_path.is_file() else None
        parsed = parse_questionnaire(lines, names)
        questions = parsed.questions

        not_read = [q.id for q in questions if q.warnings]
        warnings = list(parsed.warnings)
        if not_read:
            warnings.append(
                f"{len(not_read)} routing condition(s) are not plain codes: {', '.join(not_read[:10])}"
                f"{' ...' if len(not_read) > 10 else ''}. Step 2 reads them with the data file's labels (and the AI);"
                " any still open are marked “Check” on Mapping."
            )
        no_type = [q.id for q in questions if q.type is None]
        if no_type:
            warnings.append(
                f"{len(no_type)} question(s) have no type tag: {', '.join(no_type[:10])}{' ...' if len(no_type) > 10 else ''}."
                " The type is taken from the data file in step 2."
            )
        return {
            "summary": {
                "questions_found": len(questions),
                "with_answer_options": sum(1 for q in questions if q.options),
                "with_routing": sum(1 for q in questions if q.base_text),
                "lines_read": len(lines),
                "layout": parsed.layout,
            },
            "warnings": warnings,
        }

    # ---------------------------------------------------------------- data file (.sav), metadata only
    def data(self, path: Path) -> dict:
        meta = read_metadata(path)
        variables = meta.variables
        labelled = sum(1 for v in variables if v.value_labels)
        warnings = []
        if meta.cases == 0:
            warnings.append("The data file has no cases (respondents).")
        if variables and labelled == 0:
            warnings.append("No variable has value labels: valid codes will come from the questionnaire only.")
        personal = [v.name for v in variables if PERSONAL_NAME_RE.search(v.name)]
        if personal:
            warnings.append(
                f"Holds personal details ({', '.join(personal[:5])}{' ...' if len(personal) > 5 else ''}). "
                "They are never sent to the AI."
            )
        return {
            "summary": {
                "respondents": meta.cases,
                "variables": len(variables),
                "with_value_labels": labelled,
                "text_variables": sum(1 for v in variables if v.type == "string"),
                "with_missing_codes": sum(1 for v in variables if v.missing_values),
            },
            "warnings": warnings,
        }

    # ---------------------------------------------------------------- validation rules (.xlsx)
    def rules(self, path: Path) -> dict:
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            sheet = book.worksheets[0]
            rows = [r for r in sheet.iter_rows(values_only=True) if any(c not in (None, "") for c in r)]
            header = [str(c) for c in rows[0] if c not in (None, "")] if rows else []
            return {
                "summary": {
                    "sheets": len(book.worksheets),
                    "rules_found": max(len(rows) - 1, 0),
                    "columns": ", ".join(header[:8]),
                },
                "warnings": [] if len(rows) > 1 else ["The first sheet has no rules under its header row."],
            }
        finally:
            book.close()

    # ---------------------------------------------------------------- other source files (.sav / .csv)
    def other(self, path: Path) -> dict:
        if path.suffix.lower() == ".sav":
            meta = read_metadata(path)
            return {"summary": {"rows": meta.cases, "columns": len(meta.variables)}, "warnings": []}
        with open(path, newline="", encoding="utf-8-sig", errors="replace") as fh:
            reader = csv.reader(fh)
            header = next(reader, [])
            rows = sum(1 for _ in reader)
        return {
            "summary": {"rows": rows, "columns": len(header)},
            "warnings": [] if rows else ["The file has a header row only."],
        }
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext, kind: FileKind, path: Path, original_name: str) -> UploadResult:
    """The ONLY function the routes call for step 1. Keep its name, inputs and output."""
    try:
        output = FileChecker().check(kind.value, path, job.data_path)
    except Exception as e:        # a damaged or unexpected file: tell the user, do not crash
        raise BadRequestError(f"'{original_name}' could not be read: {e}") from e

    return UploadResult(
        job_id=job.job_id,
        kind=kind,
        file_name=original_name,
        size_bytes=path.stat().st_size,
        summary=output["summary"],
        warnings=output["warnings"],
        placeholder=False,
    )
