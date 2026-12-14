"""
STEP 5 - AMBIGUITY LIST

Lists the questions the validation script (step 4) could not fully check, so a person can decide,
and writes ambiguities.xlsx into job.reports_dir (sheet "Ambiguities", with an empty Decision column).
Each row says what is unclear and what to do about it. Works for any study.

Runs in the same call as step 4 (API 16), right after validation.run().

    Input : job (JobContext)  - uses job.reports_dir
            llm_input         - questions, variable names and labels (NO respondent data)
            validation        - the step 4 result (its `unclear` list)
    Output: AmbiguityResult
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app.models.job import JobContext
from app.models.llm import LlmInput
from app.models.results import AmbiguityItem, AmbiguityResult, OutputFile, ValidationResult

# What to do, by the start of the reason step 4 gave. First match wins.
SUGGESTIONS: list[tuple[str, str]] = [
    ("The question type is not decided", "Set the type on Logic & R (single, multi, number, open text, grid), then generate again."),
    ("No data variable", "Pick the data variable(s) on Mapping or Logic & R, or confirm the question is not in the data."),
    ("The base", "Write the base of {qid} as an R condition on Logic & R, or ALL for everyone."),
    ("No valid range", "Add the range of {qid} to the questionnaire ([NUMBOX ACCEPT low-high]) or write it in the instructions ('{qid} must be between ... and ...')."),
    ("No list of valid answers", "Add value labels in the data file, or write the valid codes in the instructions."),
]
FALLBACK = "Check this question on Logic & R and decide how it should be checked."


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class AmbiguityListWriter:
    """Turns step 4's unclear list into rows with a suggestion, and writes them to Excel."""

    COLUMNS = ["Question", "Question text", "Issue", "Suggestion", "Decision"]

    def build(self, questions: dict[str, str], unclear: list[dict], out_dir: Path) -> dict:
        rows = []
        for item in unclear:
            reason = item["reason"]
            if "not found in the data file" in reason:
                suggestion = "Fix the variable names on Logic & R (they must match the data file)."
            else:
                suggestion = next((s for start, s in SUGGESTIONS if reason.startswith(start)), FALLBACK)
                suggestion = suggestion.replace("{qid}", item["question_id"])
            rows.append({
                "question_id": item["question_id"],
                "question_text": questions.get(item["question_id"], ""),
                "issue": reason,
                "suggestion": suggestion,
                "decision": "",
            })

        wb = Workbook()
        ws = wb.active
        ws.title = "Ambiguities"
        ws.append(self.COLUMNS)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="353435")
        for r in rows:
            ws.append([r["question_id"], r["question_text"], r["issue"], r["suggestion"], r["decision"]])
        for column, width in zip("ABCDE", (12, 60, 60, 60, 30)):
            ws.column_dimensions[column].width = width
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "A2"

        out_dir.mkdir(parents=True, exist_ok=True)
        wb.save(out_dir / "ambiguities.xlsx")
        return {"file": "ambiguities.xlsx", "rows": rows}
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext, llm_input: LlmInput, validation: ValidationResult) -> AmbiguityResult:
    """The ONLY function the routes call for step 5. Keep its name, inputs and output."""
    questions = {q.id: q.text for q in llm_input.questions}
    unclear = [u.model_dump() for u in validation.unclear]
    output = AmbiguityListWriter().build(questions, unclear, job.reports_dir)

    report_path = job.reports_dir / output["file"]
    return AmbiguityResult(
        job_id=job.job_id,
        items=[AmbiguityItem(**row) for row in output["rows"]],
        report=OutputFile(name=report_path.name, size_bytes=report_path.stat().st_size),
        placeholder=False,
    )
