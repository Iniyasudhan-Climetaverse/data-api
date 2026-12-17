"""
STEP 6 - DATA CLEANING

Cleans the data file for any study and writes 3 files:
    outputs/cleaned.sav             the cleaned data (same variables, labels, value labels and missing codes)
    reports/cleaning_report.xlsx    sheets: Changes (what was changed, how many cases), Flags (looked at,
                                    not changed), Not cleaned (questions still on the ambiguity list), Info
    scripts/cleaning.R              the same cleaning as an R script, to repeat or adapt it in R

Rules (per question, from the reviewed questions; questions on the ambiguity list are NOT touched):
    answered but not asked (base is FALSE)        -> set to blank
    single / grid: code not in the answer list    -> set to blank (special codes 77/98/99 ... are kept)
    number: outside its range                     -> set to blank (special codes kept)
    multi-choice: value other than 0/1            -> set to blank
    flags only (no change): blank but asked, more than N selected in a multi-choice
Plus, when the person wrote instructions and the AI is set up (Azure / Dentsu gateway or OpenAI): extra actions written by the AI
as {variable, condition in R, new value}. Each one is tested first (the condition must read, the
variable must exist); a failing one is left out and reported.

RULE: only llm_input and instructions may go to an LLM. The answers (job.data_path) are read here for
      the cleaning itself and NEVER put in an AI prompt.

    Input : job (JobContext)   - uses job.data_path, job.scripts_dir, job.reports_dir, job.outputs_dir
            llm_input          - questions, variable names and labels (NO respondent data)
            instructions       - optional free text from the person ("" = none)
            ambiguities        - the step 5 result (questions still open)
    Output: CleaningResult
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import json
import re

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app.models.job import JobContext
from app.models.llm import LlmInput, LlmQuestion
from app.models.results import AmbiguityResult, CleaningChange, CleaningResult, OutputFile
from app.services import llm
from app.services.r_check import check_r
from app.services.r_eval import REvalError, evaluate
from app.services.sav_reader import read_data, write_data
from app.services.validation_report import BLANK, CLIP, DROP_DUPLICATE, FLAG, KEEP, code_of
from app.steps.validation import comment, find_id_variable, r_codes, r_num, r_str


def _is_text(series: pd.Series) -> bool:
    """True for a text (string) variable. pandas 3 uses a "str" type, older pandas "object": test both ways."""
    return not pd.api.types.is_numeric_dtype(series)


def _id_text(value) -> str:
    """Respondent ids as text, the same for 10006, 10006.0 and "10006" (as in the validation report)."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def _blank(series: pd.Series) -> pd.Series:
    """True where there is no answer (missing, or empty text)."""
    if _is_text(series):
        return series.isna() | (series.astype("string").str.strip() == "").fillna(True)
    return series.isna()


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class DataCleaner:
    """Applies the cleaning rules to the data (pandas) and writes the same steps as R lines."""

    def __init__(self, llm_input: LlmInput, frame: pd.DataFrame, open_ids: set[str]):
        self.input = llm_input
        self.original = frame.copy()            # conditions are always judged on the data as delivered
        self.frame = frame                      # changed in place
        self.open_ids = open_ids
        self.changes: list[dict] = []
        self.flags: list[dict] = []
        self.warnings: list[str] = []
        self.r_lines: list[str] = []
        self.used_report = False

    # ---------------------------------------------------------------- one action
    def set_blank(self, qid: str, name: str, rows: pd.Series, action: str, r_rows: str, value=None) -> None:
        """Sets `name` to blank (or `value`) where `rows` is TRUE. Records the change and the R line."""
        column = self.frame[name]
        rows = rows.fillna(False).astype(bool)
        if value is None:
            rows &= ~_blank(column)                         # only count cells that really change
            new = "" if _is_text(column) else float("nan")
            r_value = '""' if _is_text(column) else "NA"
        else:
            rows &= column.ne(value).fillna(True)
            new, r_value = value, r_num(value) if isinstance(value, (int, float)) else r_str(value)
        cases = int(rows.sum())
        self.r_lines.append(f"rows <- {r_rows}")
        self.r_lines.append(f"raw[[{r_str(name)}]][rows %in% TRUE] <- {r_value}   # {action}")
        if cases:
            self.frame.loc[rows, name] = new
            self.changes.append({"question_id": qid, "variable": name, "action": action, "cases_affected": cases})

    def flag(self, qid: str, variable: str, rows: pd.Series, what: str) -> None:
        cases = int(rows.fillna(False).astype(bool).sum())
        if cases:
            self.flags.append({"question_id": qid, "variable": variable, "flag": what, "cases": cases})

    # ---------------------------------------------------------------- one question
    def question(self, q: LlmQuestion) -> None:
        names = [n for n in q.variables if n in self.frame.columns]
        if q.type in ("DISPLAY", "UNKNOWN") or not names:
            return
        if q.id in self.open_ids:
            self.r_lines += ["", f"# ---- {q.id}: still on the ambiguity list - not cleaned ----"]
            return
        self.r_lines += ["", f"# ---- {q.id}: {comment(q.text, 70)} ({q.type}) ----"]

        # Who is asked (judged on the data as delivered).
        base = None
        if q.base == "ALL":
            base = pd.Series(True, index=self.frame.index, dtype="boolean")
            self.r_lines.append("base <- rep(TRUE, nrow(d))")
        else:
            try:
                base = evaluate(q.base, self.original)
                self.r_lines.append(f"base <- asked(quote({q.base}))")
            except REvalError as e:
                self.warnings.append(f"{q.id}: base '{q.base}' could not be used ({e}); not-asked answers were not cleaned.")
                self.r_lines.append(f"base <- rep(NA, nrow(d))   # base could not be used: {comment(q.base)}")

        multi = q.type in ("MR", "GRID_MR")
        numeric = [n for n in names if not _is_text(self.frame[n])]
        special = list(q.special_codes)

        for name in names:
            x = self.original[name]
            r_x = f"d[[{r_str(name)}]]"
            if base is not None:
                self.set_blank(q.id, name, (base == False) & ~_blank(x),          # noqa: E712 (NA stays NA)
                               f"Set to blank: answered but not asked (base: {comment(q.base, 60)})",
                               f"base %in% FALSE & !is_blank({r_x})")
            if name not in numeric:
                continue
            if multi:
                allowed = [0, 1] + special
                self.set_blank(q.id, name, ~_blank(x) & ~x.isin(allowed), "Set to blank: value other than 0/1",
                               f"!is_blank({r_x}) & !({r_x} %in% {r_codes(allowed)})")
            elif q.type == "NUM" and q.valid_range:
                lo, hi = q.valid_range
                self.set_blank(q.id, name, ~_blank(x) & ~x.isin(special) & ((x < lo) | (x > hi)),
                               f"Set to blank: outside the range {r_num(lo)}-{r_num(hi)}",
                               f"!is_blank({r_x}) & !({r_x} %in% {r_codes(special) if special else 'c()'}) & ({r_x} < {r_num(lo)} | {r_x} > {r_num(hi)})")
            elif q.type != "NUM" and q.options:
                allowed = [o.code for o in q.options] + special
                self.set_blank(q.id, name, ~_blank(x) & ~x.isin(allowed), "Set to blank: code not in the answer list",
                               f"!is_blank({r_x}) & !({r_x} %in% {r_codes(allowed)})")

        # Flags only: a person decides, nothing is changed.
        if base is not None:
            if multi and numeric:
                picked = sum(self.original[n].isin([1]).astype(int) for n in numeric)
                label = f"{numeric[0]}..{numeric[-1]}"
                self.flag(q.id, label, (base == True) & (picked == 0), "Nothing selected but asked")   # noqa: E712
                if q.max_choices:
                    self.flag(q.id, label, picked > q.max_choices, f"More than {q.max_choices} selected")
            else:
                for name in names:
                    self.flag(q.id, name, (base == True) & _blank(self.original[name]), "Blank but asked")   # noqa: E712

    # ---------------------------------------------------------------- AI actions from the instructions
    def ai_actions(self, instructions: str) -> None:
        payload = {
            "instructions": instructions,
            "questions": [q.model_dump() for q in self.input.questions if q.type != "DISPLAY"],
            "variables": [v.model_dump() for v in self.input.variables],
        }
        task = (
            "Turn the cleaning instructions into data-cleaning actions. Each action sets ONE variable to a new "
            "value (a number, or \"NA\" for blank) for the rows where an R condition is TRUE. Conditions may use: "
            "variable names from DATA, numbers, == != < <= > >= %in% c() a:b is.na() & | ! and brackets. Only do "
            'what the instructions ask. Reply as JSON: {"actions": [{"question": "...", "variable": "...", '
            '"condition": "...", "set_to": "NA", "description": "..."}], "not_possible": ["...and why"]}'
        )
        answer = llm.ask_json(task, payload)
        allowed_vars = {v.name for v in self.input.variables}
        self.r_lines += ["", "# ---- EXTRA ACTIONS FROM YOUR INSTRUCTIONS (written by the AI - please review) ----"]
        for item in answer.get("actions", []) or []:
            name = str(item.get("variable") or "")
            condition = str(item.get("condition") or "")
            about = comment(item.get("description") or "AI action", 80)
            set_to = item.get("set_to", "NA")
            if name not in allowed_vars or name not in self.frame.columns:
                self.warnings.append(f"An AI action was left out ({about}): {name or 'no variable'} is not one of the study's variables.")
                continue
            try:
                rows = evaluate(condition, self.original)
            except REvalError as e:
                self.warnings.append(f"An AI action was left out ({about}): condition '{condition}' cannot be used ({e}).")
                continue
            if str(set_to).upper() in ("NA", "BLANK", "NONE", ""):
                value = None
            else:
                try:
                    value = float(set_to)
                except (TypeError, ValueError):
                    self.warnings.append(f"An AI action was left out ({about}): new value '{set_to}' is not a number or NA.")
                    continue
            self.r_lines.append(f"# {about}")
            self.set_blank(str(item.get("question") or name), name, rows, f"AI: {about}", f"asked(quote({condition}))", value)
        for part in answer.get("not_possible", []) or []:
            self.warnings.append(f"From your instructions, not done: {comment(part, 160)}")

    # ---------------------------------------------------------------- actions chosen for the validation report
    def from_report(self, groups: list[dict], id_variable: str | None) -> None:
        """
        Applies the action the person chose for each problem of the validation report (API 29),
        to exactly the respondents the report lists (matched on the id variable, or row number).
        """
        if id_variable:
            ids = self.original[id_variable].map(_id_text)
            self.r_lines += ["", "# ---- ACTIONS CHOSEN FOR THE VALIDATION REPORT ----",
                             f"rid <- as.character(d[[{r_str(id_variable)}]])   # respondent ids, as in the report"]
        else:
            ids = pd.Series([str(i + 1) for i in range(len(self.original))], index=self.original.index)
            self.r_lines += ["", "# ---- ACTIONS CHOSEN FOR THE VALIDATION REPORT ----",
                             "rid <- as.character(seq_len(nrow(d)))   # no id variable: row numbers, as in the report"]
        questions = {q.id: q for q in self.input.questions}
        drop = pd.Series(False, index=self.original.index)

        for g in groups:
            action, issue, qid = g["action"], g["issue"], g["question_id"]
            wanted = set(g["ids"])
            rows = ids.isin(wanted)
            if int(rows.sum()) < len(wanted):
                self.warnings.append(f"{qid} · {issue}: {len(wanted) - int(rows.sum())} id(s) from the report are not in the data file.")
            r_rows = f"rid %in% {r_codes([str(i) for i in sorted(wanted)])}"
            names = self._report_variables(g["variable"], questions.get(qid))
            self.r_lines.append(f"# {qid} · {g['variable']} · {issue} -> {action}")

            if action in (KEEP, FLAG):
                self.flags.append({"question_id": qid, "variable": g["variable"], "flag": f"{issue} ({action})",
                                   "cases": int(rows.sum())})
            elif action == DROP_DUPLICATE:
                later = rows & ids.duplicated(keep="first")
                drop |= later
                self.r_lines.append(f"drop_rows <- {r_rows} & duplicated(rid)")
            elif action == BLANK:
                for name in names:
                    self.set_blank(qid, name, rows, f"Set to blank: {issue} (validation report)", r_rows)
            elif action == CLIP:
                limits = self._range(issue, questions.get(qid))
                if limits is None:
                    self.warnings.append(f"{qid} · {issue}: no range known, so it was not changed.")
                    continue
                lo, hi = limits
                for name in names:
                    x = self.original[name]
                    r_x = f"d[[{r_str(name)}]]"
                    self.set_blank(qid, name, rows & (x < lo), f"Set to {r_num(lo)} (bottom of the range)", f"{r_rows} & {r_x} < {r_num(lo)}", lo)
                    self.set_blank(qid, name, rows & (x > hi), f"Set to {r_num(hi)} (top of the range)", f"{r_rows} & {r_x} > {r_num(hi)}", hi)
            elif code_of(action) is not None:
                for name in names:
                    self.set_blank(qid, name, rows, f"{action} (validation report)", r_rows, code_of(action))
            else:
                self.warnings.append(f"{qid} · {issue}: unknown action '{action}', nothing changed.")

        if drop.any():
            cases = int(drop.sum())
            self.frame.drop(index=self.frame.index[drop], inplace=True)
            self.changes.append({"question_id": "ID", "variable": id_variable or "row", "action": "Dropped the later duplicate",
                                 "cases_affected": cases})
            self.r_lines.append("raw <- raw[!(drop_rows %in% TRUE), ]   # drop the later duplicates (done last)")

    def _report_variables(self, variable: str, q) -> list[str]:
        """The data variables of a report row: one variable, or all of a multi-choice ("Q3_1..Q3_5")."""
        if ".." in variable and q is not None:
            return [n for n in q.variables if n in self.frame.columns]
        return [variable] if variable in self.frame.columns else []

    @staticmethod
    def _range(issue: str, q) -> tuple[float, float] | None:
        m = re.search(r"range (-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)", issue)
        if m:
            return float(m.group(1)), float(m.group(2))
        if q is not None and q.valid_range:
            return float(q.valid_range[0]), float(q.valid_range[1])
        return None

    def run(self, instructions: str, report_groups: list[dict] | None = None, id_variable: str | None = None) -> None:
        if report_groups:
            self.used_report = True
            self.from_report(report_groups, id_variable)       # the person chose an action per problem
        else:
            for q in self.input.questions:                      # no report: the default rules
                self.question(q)
        if instructions.strip():
            if llm.llm_available():
                try:
                    self.ai_actions(instructions)
                except llm.LlmError as e:
                    self.warnings.append(f"{e} Only the rule-based cleaning was done.")
            else:
                self.warnings.append(llm.setup_hint() + " Your instructions are listed in the script, but only the rule-based cleaning was done.")


class CleaningFiles:
    """Writes cleaning.R and cleaning_report.xlsx."""

    def script(self, study: str, instructions: str, id_variable: str | None, lines: list[str], path: Path) -> list[str]:
        head = [
            "# ============================================================",
            f"# {study} - data cleaning script",
            f"# Made by Data Validation & Cleaning on {date.today().isoformat()}",
            "# Does the same cleaning as the cleaned .sav made by the app, so you can repeat or adapt it.",
        ]
        if instructions.strip():
            head.append("# Instructions from the user:")
            head += [f"#   {comment(line, 120)}" for line in instructions.strip().splitlines() if line.strip()]
        head += [
            "# Review before running. Runs in your own R environment only.",
            "# ============================================================",
            "",
            "# ---- SETTINGS ----",
            'data_file <- ""   # leave blank to pick the .sav file in a dialog',
            'out_file  <- ""   # leave blank: <data file>_cleaned.sav next to the data file',
            "",
            "# ---- LIBRARIES AND DATA ----",
            'for (p in c("haven")) if (!requireNamespace(p, quietly = TRUE)) install.packages(p)',
            "library(haven)",
            'if (data_file == "") data_file <- file.choose()',
            'if (out_file == "") out_file <- sub("\\\\.sav$", "_cleaned.sav", data_file, ignore.case = TRUE)',
            "raw <- read_sav(data_file, user_na = TRUE)          # the file that is cleaned and saved",
            "d <- as.data.frame(lapply(raw, function(x) as.vector(zap_labels(x, user_na = TRUE))),",
            "                   stringsAsFactors = FALSE, check.names = FALSE)   # values as delivered, for the conditions",
            "",
            "# ---- HELPERS ----",
            'is_blank <- function(x) is.na(x) | (is.character(x) & trimws(x) == "")',
            "asked <- function(condition) {   # TRUE = asked, FALSE = not asked, NA = could not be worked out",
            "  result <- tryCatch(eval(condition, d), error = function(e) {",
            '    message("Condition not used: ", deparse(condition), " (", conditionMessage(e), ")")',
            "    NA",
            "  })",
            "  rep_len(as.logical(result), nrow(d))",
            "}",
        ]
        foot = ["", "# ---- SAVE ----", "write_sav(raw, out_file)", 'cat("Done. Cleaned file:", out_file, "\\n")']
        text = "\n".join(head + lines + foot) + "\n"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        problems = check_r(text)
        return [f"The cleaning script check found: {problems[0]}"] if problems else []

    def report(self, study: str, data_name: str, cleaner: DataCleaner, open_items: list, instructions: str, path: Path) -> None:
        wb = Workbook()
        sheets = [
            ("Changes", ["Question", "Variable", "Action", "Cases"],
             [[c["question_id"], c["variable"], c["action"], c["cases_affected"]] for c in cleaner.changes]),
            ("Flags", ["Question", "Variable", "Flag (not changed)", "Cases"],
             [[f["question_id"], f["variable"], f["flag"], f["cases"]] for f in cleaner.flags]),
            ("Not cleaned", ["Question", "Why (from the ambiguity list)"],
             [[i.question_id, i.issue] for i in open_items]),
            ("Info", ["Item", "Value"], [
                ["Study", study], ["Made on", date.today().isoformat()], ["Data file", data_name],
                ["Cases", len(cleaner.frame)], ["Changes", sum(c["cases_affected"] for c in cleaner.changes)],
                ["Cleaned by", "the actions chosen for the validation report" if cleaner.used_report else "the default rules"],
                ["Instructions", instructions.strip() or "(none)"],
            ]),
        ]
        for n, (title, header, rows) in enumerate(sheets):
            ws = wb.active if n == 0 else wb.create_sheet()
            ws.title = title
            ws.append(header)
            for cell in ws[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="353435")
            for row in rows:
                ws.append(row)
            for i, width in enumerate((14, 22, 70, 12)[:len(header)]):
                ws.column_dimensions["ABCD"[i]].width = width
            for row in ws.iter_rows(min_row=2):
                for cell in row:
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
            ws.freeze_panes = "A2"
        path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(path)
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext, llm_input: LlmInput, instructions: str, ambiguities: AmbiguityResult) -> CleaningResult:
    """The ONLY function the routes call for step 6. Keep its name, inputs and output."""
    frame, meta = read_data(job.data_path)               # the answers: for cleaning only, never for the AI
    id_variable = find_id_variable(list(frame.columns))

    # The validation report from R, with the action chosen per problem (APIs 28-29), if one was uploaded.
    issues_file = job.inputs_dir / "cleaning_issues.json"
    report_groups = json.loads(issues_file.read_text(encoding="utf-8")) if issues_file.is_file() else None

    cleaner = DataCleaner(llm_input, frame, {item.question_id for item in ambiguities.items})
    cleaner.run(instructions, report_groups, id_variable)

    script_path = job.scripts_dir / "cleaning.R"
    report_path = job.reports_dir / "cleaning_report.xlsx"
    data_path = job.outputs_dir / "cleaned.sav"
    files = CleaningFiles()
    warnings = cleaner.warnings + files.script(job.study_name, instructions, id_variable, cleaner.r_lines, script_path)
    files.report(job.study_name, job.data_path.name, cleaner, ambiguities.items, instructions, report_path)
    data_path.parent.mkdir(parents=True, exist_ok=True)
    write_data(cleaner.frame, meta, data_path)
    if not report_groups:
        warnings += [f"{i.question_id}: still on the ambiguity list, not cleaned." for i in ambiguities.items]

    def file_info(path: Path) -> OutputFile:
        return OutputFile(name=path.name, size_bytes=path.stat().st_size)

    return CleaningResult(
        job_id=job.job_id,
        script=file_info(script_path),
        report=file_info(report_path),
        cleaned_data=file_info(data_path),
        changes=[CleaningChange(**c) for c in cleaner.changes],
        used_instructions=bool(instructions.strip()),
        warnings=warnings,
        placeholder=False,
    )
