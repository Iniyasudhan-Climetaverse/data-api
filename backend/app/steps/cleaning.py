"""
STEP 6 - DATA CLEANING

Writes 3 files:
    scripts/cleaning.R              R script that cleans the data file
    reports/cleaning_report.xlsx    what was changed (one row per change)
    outputs/cleaned.sav             the cleaned data file

    Input : job (JobContext)   - uses job.data_path, job.scripts_dir, job.reports_dir, job.outputs_dir
            llm_input          - questions, variable names and labels (NO respondent data)
            instructions       - optional free text from the person for the LLM ("" = none)
            ambiguities        - the step 5 result (questions still open)
    Output: CleaningResult

RULE: only llm_input and instructions may go to an LLM. job.data_path is for the
      cleaning itself (reading and writing the .sav), never for an LLM prompt.
"""
from __future__ import annotations

import shutil
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font

from app.models.job import JobContext
from app.models.llm import LlmInput
from app.models.results import AmbiguityResult, CleaningChange, CleaningResult, OutputFile


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class DummyCleaning:
    """
    PLACEHOLDER. Does not call an LLM and does not change the data:
      * cleaning.R  - blanks answers of respondents who are not in a question's base
      * report      - one row per change, with SAMPLE case counts
      * cleaned.sav - an unchanged COPY of the uploaded data file
    """

    def clean(self, llm_input: dict, instructions: str, open_questions: list[str],
              data_path: Path, scripts_dir: Path, reports_dir: Path, outputs_dir: Path) -> dict:
        # ---- 1. decide the changes: every question with a base gets "blank when not in base"
        changes = []
        for q in llm_input["questions"]:
            if q["base"].strip().upper() == "ALL" or q["id"] in open_questions:
                continue
            for var in q["variables"]:
                changes.append({
                    "question_id": q["id"], "variable": var, "base": q["base"],
                    "action": f"Set to blank when not in base ({q['base']})",
                    "cases_affected": 1 + len(changes),          # SAMPLE number
                })

        # ---- 2. write the 3 files
        for folder in (scripts_dir, reports_dir, outputs_dir):
            folder.mkdir(parents=True, exist_ok=True)
        self._write_script(scripts_dir / "cleaning.R", llm_input["study_name"], instructions, changes)
        self._write_report(reports_dir / "cleaning_report.xlsx", llm_input["study_name"], instructions, changes)
        shutil.copyfile(data_path, outputs_dir / "cleaned.sav")    # placeholder: unchanged copy

        warnings = [f"{qid}: still on the ambiguity list, not cleaned." for qid in open_questions]
        return {"script": "cleaning.R", "report": "cleaning_report.xlsx", "cleaned_data": "cleaned.sav",
                "changes": changes, "warnings": warnings}

    @staticmethod
    def _write_script(path: Path, study: str, instructions: str, changes: list[dict]) -> None:
        lines = [
            "# ============================================================",
            f"# {study} - data cleaning script",
            "# PLACEHOLDER script made by DummyCleaning (not the real logic)",
            f"# Made on {date.today().isoformat()}",
        ]
        if instructions.strip():
            lines.append("# Instructions from the user:")
            lines += [f"#   {line}" for line in instructions.strip().splitlines()]
        lines += [
            "# ============================================================",
            "",
            "# ---- SETTINGS ----",
            'data_file <- ""                      # leave blank to pick the .sav file in a dialog',
            'if (data_file == "") data_file <- file.choose()',
            "",
            "# ---- LIBRARIES AND DATA ----",
            'if (!requireNamespace("haven", quietly = TRUE)) install.packages("haven")',
            "library(haven)",
            "df <- read_sav(data_file)",
        ]
        for c in changes:
            lines += [
                "",
                f"# ---- {c['question_id']} / {c['variable']}: {c['action']} ----",
                f"not_in_base <- !(with(df, {c['base']}) %in% TRUE)",
                f"df${c['variable']}[not_in_base] <- NA",
            ]
        lines += [
            "",
            "# ---- SAVE ----",
            'out_file <- sub("\\\\.sav$", "_cleaned.sav", data_file)',
            "write_sav(df, out_file)",
            'cat("Done. Cleaned file:", out_file, "\\n")',
        ]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    @staticmethod
    def _write_report(path: Path, study: str, instructions: str, changes: list[dict]) -> None:
        wb = Workbook()
        ws = wb.active
        ws.title = "Changes"
        ws.append(["Question", "Variable", "Action", "Cases affected"])
        for c in changes:
            ws.append([c["question_id"], c["variable"], c["action"], c["cases_affected"]])
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for column, width in zip("ABCD", [10, 12, 60, 15]):
            ws.column_dimensions[column].width = width

        info = wb.create_sheet("Info")
        info.append(["Study", study])
        info.append(["Note", "PLACEHOLDER report: case counts are sample numbers."])
        info.append(["Instructions", instructions or "(none)"])
        wb.save(path)
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext, llm_input: LlmInput, instructions: str, ambiguities: AmbiguityResult) -> CleaningResult:
    """The ONLY function the routes call for step 6. Keep its name, inputs and output."""
    open_questions = [item.question_id for item in ambiguities.items]
    output = DummyCleaning().clean(                    # later: call the real class here
        llm_input.model_dump(), instructions, open_questions,
        job.data_path, job.scripts_dir, job.reports_dir, job.outputs_dir,
    )

    def file_info(folder: Path, name: str) -> OutputFile:
        return OutputFile(name=name, size_bytes=(folder / name).stat().st_size)

    return CleaningResult(
        job_id=job.job_id,
        script=file_info(job.scripts_dir, output["script"]),
        report=file_info(job.reports_dir, output["report"]),
        cleaned_data=file_info(job.outputs_dir, output["cleaned_data"]),
        changes=[CleaningChange(question_id=c["question_id"], variable=c["variable"],
                                action=c["action"], cases_affected=c["cases_affected"]) for c in output["changes"]],
        used_instructions=bool(instructions.strip()),
        warnings=output["warnings"],
        placeholder=True,                              # later: False
    )
