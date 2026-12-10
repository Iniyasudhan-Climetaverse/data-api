"""
STEP 5 - AMBIGUITY LIST

Lists the questions the validation script (step 4) could not decide on its own,
so a person can decide. Writes ambiguities.xlsx into job.reports_dir.

Runs in the same call as step 4 (API 16), right after validation.run().

    Input : job (JobContext)  - uses job.reports_dir
            llm_input         - questions, variable names and labels (NO respondent data)
            validation        - the step 4 result (its `unclear` list)
    Output: AmbiguityResult
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

from app.models.job import JobContext
from app.models.llm import LlmInput
from app.models.results import AmbiguityItem, AmbiguityResult, OutputFile, ValidationResult


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class DummyAmbiguity:
    """
    PLACEHOLDER. Turns step 4's "unclear" list into rows, adds a simple suggestion,
    and writes them to an Excel file with an empty "Decision" column for the person.
    """
    COLUMNS = ["Question", "Question text", "Issue", "Suggestion", "Decision"]

    def build(self, questions: list[dict], unclear: list[dict], out_dir: Path) -> dict:
        text_of = {q["id"]: q["text"] for q in questions}
        rows = []
        for item in unclear:
            rows.append({
                "question_id": item["question_id"],
                "question_text": text_of.get(item["question_id"], ""),
                "issue": item["reason"],
                "suggestion": "Set the type and variables in step 2, or confirm the rule here (sample suggestion).",
                "decision": "",
            })

        wb = Workbook()
        ws = wb.active
        ws.title = "Ambiguities"
        ws.append(self.COLUMNS)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for row in rows:
            ws.append([row["question_id"], row["question_text"], row["issue"], row["suggestion"], row["decision"]])
        for column, width in zip("ABCDE", [10, 50, 60, 60, 30]):
            ws.column_dimensions[column].width = width

        out_dir.mkdir(parents=True, exist_ok=True)
        wb.save(out_dir / "ambiguities.xlsx")
        return {"file": "ambiguities.xlsx", "rows": rows}
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext, llm_input: LlmInput, validation: ValidationResult) -> AmbiguityResult:
    """The ONLY function the routes call for step 5. Keep its name, inputs and output."""
    questions = [q.model_dump() for q in llm_input.questions]
    unclear = [u.model_dump() for u in validation.unclear]
    output = DummyAmbiguity().build(questions, unclear, job.reports_dir)   # later: real class

    report_path = job.reports_dir / output["file"]
    return AmbiguityResult(
        job_id=job.job_id,
        items=[AmbiguityItem(**row) for row in output["rows"]],
        report=OutputFile(name=report_path.name, size_bytes=report_path.stat().st_size),
        placeholder=True,                              # later: False
    )
