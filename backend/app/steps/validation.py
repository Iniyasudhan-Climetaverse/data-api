"""
STEP 4 - DATA VALIDATION

Writes validation.R into job.scripts_dir. The person runs this R script on their own laptop
against the data file; the script lists the errors it finds.

    Input : job (JobContext)  - uses job.scripts_dir
            llm_input         - questions, variable names and labels (NO respondent data)
            instructions      - optional free text from the person for the LLM ("" = none)
    Output: ValidationResult  - also lists the questions it could not decide (they go to step 5)
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from app.models.job import JobContext
from app.models.llm import LlmInput
from app.models.results import OutputFile, UnclearItem, ValidationResult


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class DummyValidation:
    """
    PLACEHOLDER. Does not call an LLM. Writes a simple R script with one section per question
    (blank / not in base / code checks) and marks a few questions as "unclear" for step 5.
    """

    def generate(self, llm_input: dict, instructions: str, out_dir: Path) -> dict:
        codes = {v["name"]: list(v["value_labels"]) for v in llm_input["variables"]}
        lines = self._header(llm_input["study_name"], instructions)
        unclear = []
        sections = 0

        for q in llm_input["questions"]:
            lines += ["", f"# ---- {q['id']}: {q['text'][:60]} ({q['type']}) ----"]
            if q["type"] == "DISPLAY":
                lines.append("# Display text only. No data, nothing to check.")
                continue
            if q["type"] == "UNKNOWN" or not q["variables"]:
                lines.append("# SKIPPED: type or variables unknown. See the ambiguity list.")
                unclear.append({"question_id": q["id"], "reason": "Type or data variables unknown, no checks written."})
                continue

            sections += 1
            lines.append(self._base_line(q["base"]))
            lines += self._checks(q, codes)

            if "MODE_START" in q["base"]:
                unclear.append({"question_id": q["id"],
                                "reason": f"Base '{q['base']}' uses interview mode codes. Please confirm the codes."})
            if q["type"] == "NUM":
                unclear.append({"question_id": q["id"],
                                "reason": "No valid range found. Only blank and base checks were written."})

        lines += self._footer()
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "validation.R").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        return {"file": "validation.R", "sections": sections, "unclear": unclear, "warnings": []}

    # ---------------------------------------------------------------- pieces of the R script
    @staticmethod
    def _header(study: str, instructions: str) -> list[str]:
        lines = [
            "# ============================================================",
            f"# {study} - data validation script",
            "# PLACEHOLDER script made by DummyValidation (not the real logic)",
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
            'for (p in c("haven", "dplyr", "writexl")) if (!requireNamespace(p, quietly = TRUE)) install.packages(p)',
            "library(haven); library(dplyr); library(writexl)",
            "df <- read_sav(data_file)",
            "",
            "# ---- HELPERS ----",
            "errors <- list()",
            "add_error <- function(question, variable, rows, message) {",
            "  rows <- rows & !is.na(rows)",
            "  if (any(rows)) errors[[length(errors) + 1]] <<- data.frame(",
            "    CaseId = df$CaseId[rows], Question = question, Variable = variable, Error = message)",
            "}",
            'is_blank <- function(x) is.na(x) | (is.character(x) & trimws(x) == "")',
        ]
        return lines

    @staticmethod
    def _base_line(base: str) -> str:
        if base.strip().upper() == "ALL":
            return "base <- rep(TRUE, nrow(df))   # everyone"
        return f"base <- with(df, {base})   # who is asked"

    @staticmethod
    def _checks(q: dict, codes: dict) -> list[str]:
        qid = q["id"]
        if q["type"] == "MR":
            vars_r = "c(" + ", ".join(f'"{v}"' for v in q["variables"]) + ")"
            return [
                f"selected <- rowSums(df[, {vars_r}] == 1, na.rm = TRUE)",
                f'add_error("{qid}", "{qid}", base & selected == 0, "No option selected but in base")',
                f'add_error("{qid}", "{qid}", !base & selected > 0, "Answered but not in base")',
            ]
        lines = []
        for var in q["variables"]:
            lines += [
                f'add_error("{qid}", "{var}", base & is_blank(df${var}), "Blank but in base")',
                f'add_error("{qid}", "{var}", !base & !is_blank(df${var}), "Answered but not in base")',
            ]
            if q["type"] in ("SR", "GRID") and codes.get(var):
                valid = ", ".join(codes[var])
                lines.append(
                    f'add_error("{qid}", "{var}", !is_blank(df${var}) & !(df${var} %in% c({valid})), "Code not allowed")'
                )
        return lines

    @staticmethod
    def _footer() -> list[str]:
        return [
            "",
            "# ---- OUTPUT ----",
            "report <- if (length(errors)) bind_rows(errors) else",
            "  data.frame(CaseId = numeric(), Question = character(), Variable = character(), Error = character())",
            'out_file <- sub("\\\\.sav$", "_validation_report.xlsx", data_file)',
            "write_xlsx(list(Errors = report), out_file)",
            'cat("Done. Errors found:", nrow(report), "->", out_file, "\\n")',
        ]
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext, llm_input: LlmInput, instructions: str) -> ValidationResult:
    """The ONLY function the routes call for step 4. Keep its name, inputs and output."""
    output = DummyValidation().generate(llm_input.model_dump(), instructions, job.scripts_dir)  # later: real class

    script_path = job.scripts_dir / output["file"]
    return ValidationResult(
        job_id=job.job_id,
        script=OutputFile(name=script_path.name, size_bytes=script_path.stat().st_size),
        sections=output["sections"],
        used_instructions=bool(instructions.strip()),
        unclear=[UnclearItem(**item) for item in output["unclear"]],
        warnings=output["warnings"],
        placeholder=True,                              # later: False
    )
