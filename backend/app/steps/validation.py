"""
STEP 4 - DATA VALIDATION

Writes validation.R into job.scripts_dir, for any study. The person runs it in their own R on the
data file; it writes <data file>_validation_report.xlsx with one row per problem (sheet Issues)
and a count per question and problem (sheet Summary).

What it checks, per question type (from the reviewed questions of step 2):
    every question   blank but asked / answered but not asked (using its base)
    single / grid    the code is in the list of answers or a special code (77, 98, 99 ...)
    number           the value is inside its range (or a special code)
    multi-choice     nothing selected but asked / selected but not asked / more than N selected
    grid             same answer in every row (straightlining)
    open text        blank but asked / answered but not asked
    whole file       duplicate respondent ids
Plus the checks the person added per question on Logic & R (valid codes, range, not empty, who is asked,
a rule that must be true); they are written inside that question's part of the script.
Plus, when the person wrote instructions and the AI is set up (Azure / Dentsu gateway or OpenAI): extra checks written by the AI
from those instructions. Each AI check is tested first (brackets, quotes, unsafe commands, names
that are not in the data); a failing one is left out and reported.

What it cannot check is listed as "unclear" -> the ambiguity list (step 5).

    Input : job (JobContext)  - uses job.scripts_dir and job.data_path (metadata only, for the id variable)
            llm_input         - questions, variable names and labels (NO respondent data)
            instructions      - optional free text from the person ("" = none)
    Output: ValidationResult
"""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from app.models.job import CustomCheck, JobContext
from app.models.llm import LlmInput, LlmQuestion
from app.models.results import OutputFile, UnclearItem, ValidationResult
from app.services import llm
from app.services.r_check import check_r, names_used, unsafe_calls
from app.services.sav_reader import read_metadata

# Likely names of the respondent id variable, best first.
ID_NAMES = ["caseid", "respid", "resp_id", "respondent_id", "respondentid", "id", "panelistid", "record", "serial"]


def r_str(text: str) -> str:
    """A Python string as an R string literal."""
    return '"' + str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def r_num(value) -> str:
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def r_codes(values) -> str:
    """[1, 2, 3, 77] -> 'c(1, 2, 3, 77)'; text codes are quoted."""
    parts = [r_num(v) if isinstance(v, (int, float)) else r_str(v) for v in values]
    return f"c({', '.join(parts)})"


def comment(text: str, width: int = 90) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()[:width]


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class ValidationScriptWriter:
    """Writes validation.R from the reviewed questions (rules), plus optional AI checks."""

    def __init__(self, llm_input: LlmInput, id_variable: str | None, custom_checks: list[CustomCheck] | None = None):
        self.input = llm_input
        self.custom = list(custom_checks or [])
        self.vars = {v.name: v for v in llm_input.variables}
        self.id_variable = id_variable
        self.unclear: list[dict] = []
        self.warnings: list[str] = []
        self.checks = 0

    # ---------------------------------------------------------------- small builders
    def _issue(self, qid: str, variable: str, condition: str, text: str) -> str:
        self.checks += 1
        return f"add_issue({r_str(qid)}, {r_str(variable)}, {condition}, {r_str(text)})"

    def _unclear(self, q: LlmQuestion, reason: str) -> None:
        """One row per question and reason on the ambiguity list (a grid has many variables)."""
        item = {"question_id": q.id, "reason": reason}
        if item not in self.unclear:
            self.unclear.append(item)

    def _allowed(self, q: LlmQuestion) -> list:
        codes = [o.code for o in q.options] + list(q.special_codes)
        return list(dict.fromkeys(codes))

    # ---------------------------------------------------------------- one question
    def section(self, q: LlmQuestion) -> list[str]:
        """The standard checks of one question, then the checks the person added for it."""
        return self._standard(q) + self._custom_checks(q)

    def _standard(self, q: LlmQuestion) -> list[str]:
        lines = ["", f"# ---- {q.id}: {comment(q.text, 70)} ({q.type}) ----"]
        if q.type == "DISPLAY":
            lines.append("# Display text only. No data, nothing to check.")
            return lines
        if q.type == "UNKNOWN":
            self._unclear(q, "The question type is not decided, so no checks were written.")
            lines.append("# SKIPPED: the question type is not decided. See the ambiguity list.")
            return lines
        missing = [n for n in q.variables if n not in self.vars]
        present = [n for n in q.variables if n in self.vars]
        if not present:
            self._unclear(q, "No data variable is linked to this question, so it cannot be checked.")
            lines.append("# SKIPPED: no data variable. See the ambiguity list.")
            return lines
        if missing:
            self._unclear(q, f"{', '.join(missing)} not found in the data file; only the other variables are checked.")

        # Base: who is asked. NA (base could not be worked out in R) = no asked/not-asked checks.
        if q.base == "ALL":
            lines.append("base <- rep(TRUE, nrow(d))   # everyone")
        elif check_r(q.base):
            self._unclear(q, f"The base '{q.base}' is not valid R. Fix it on Logic & R.")
            lines.append(f"base <- rep(NA, nrow(d))   # base not valid R: {comment(q.base)}")
        else:
            lines.append(f"base <- asked(quote({q.base}))   # who is asked")

        numeric = [n for n in present if self.vars[n].type != "string"]
        text = [n for n in present if self.vars[n].type == "string"]

        if q.type in ("MR", "GRID_MR") and numeric:
            lines += self._multi(q, numeric)
        elif q.type == "OE" or not numeric:
            for n in text or present:
                lines += self._asked_checks(q, n)
        else:
            for n in numeric:
                lines += self._asked_checks(q, n)
                lines += self._value_checks(q, n)
            if q.type == "GRID" and len(numeric) >= 3:
                lines += self._straightlining(q, numeric)
        return lines

    def _asked_checks(self, q: LlmQuestion, name: str) -> list[str]:
        return [
            f"x <- d[[{r_str(name)}]]",
            self._issue(q.id, name, "base %in% TRUE & is_blank(x)", "Blank but asked"),
            self._issue(q.id, name, "base %in% FALSE & !is_blank(x)", "Answered but not asked"),
        ]

    def _value_checks(self, q: LlmQuestion, name: str) -> list[str]:
        special = r_codes(q.special_codes) if q.special_codes else "c()"
        if q.type == "NUM":
            if q.valid_range:
                lo, hi = r_num(q.valid_range[0]), r_num(q.valid_range[1])
                return [self._issue(q.id, name, f"!is_blank(x) & !(x %in% {special}) & (x < {lo} | x > {hi})",
                                    f"Outside the range {lo}-{hi}")]
            self._unclear(q, "No valid range for this number question; only blank / not-asked checks were written.")
            return ["# No valid range known: set it in the questionnaire ([NUMBOX ACCEPT a-b]) or via instructions."]
        allowed = self._allowed(q)
        if not allowed:
            self._unclear(q, "No list of valid answers; only blank / not-asked checks were written.")
            return ["# No list of valid answers known."]
        return [self._issue(q.id, name, f"!is_blank(x) & !(x %in% {r_codes(allowed)})", "Code not allowed")]

    def _multi(self, q: LlmQuestion, names: list[str]) -> list[str]:
        label = f"{names[0]}..{names[-1]}" if len(names) > 1 else names[0]
        lines = [
            f"vars <- {r_codes(names)}",
            "picked <- Reduce(`+`, lapply(vars, function(n) d[[n]] %in% 1))",
            self._issue(q.id, label, "base %in% TRUE & picked == 0", "Nothing selected but asked"),
            self._issue(q.id, label, "base %in% FALSE & picked > 0", "Selected but not asked"),
        ]
        if q.max_choices:
            lines.append(self._issue(q.id, label, f"picked > {q.max_choices}", f"More than {q.max_choices} selected"))
        allowed = r_codes([0, 1] + list(q.special_codes))
        lines.append(f"for (n in vars) add_issue({r_str(q.id)}, n, !is_blank(d[[n]]) & !(d[[n]] %in% {allowed}), \"Code not allowed (only 0/1)\")")
        self.checks += 1
        return lines

    def _straightlining(self, q: LlmQuestion, names: list[str]) -> list[str]:
        special = r_codes(q.special_codes) if q.special_codes else "c()"
        return [
            f"grid <- d[{r_codes(names)}]",
            f"same <- apply(grid, 1, function(r) {{ r <- r[!is.na(r) & !(r %in% {special})]; length(r) == ncol(grid) && length(unique(r)) == 1 }})",
            self._issue(q.id, f"{names[0]}..{names[-1]}", "same", "Same answer in every row (straightlining)"),
        ]

    # ---------------------------------------------------------------- checks added by the person
    def _custom_checks(self, q: LlmQuestion) -> list[str]:
        mine = [c for c in self.custom if c.question_id == q.id]
        if not mine or q.type == "DISPLAY":
            return []
        lines = ["# Checks you added:"]
        if q.base == "ALL":
            lines.append("base_mine <- rep(TRUE, nrow(d))")
        elif check_r(q.base):
            lines.append("base_mine <- rep(NA, nrow(d))   # base not valid R")
        else:
            lines.append(f"base_mine <- asked(quote({q.base}))")
        for c in mine:
            names = [c.variable] if c.variable else list(q.variables)
            names = [n for n in names if n in self.vars]
            if not names:
                self.warnings.append(f"Your check on {q.id} was left out: its variable is not in the data file.")
                continue
            lines += self._one_custom(q, c, names)
        return lines if len(lines) > 2 else []

    def _one_custom(self, q: LlmQuestion, c: CustomCheck, names: list[str]) -> list[str]:
        tail = f" - {comment(c.note, 60)}" if c.note.strip() else " (your check)"
        out: list[str] = []
        if c.kind in ("asked_if", "must_be_true"):
            cond = c.condition.strip()
            problems = check_r(cond)
            unsafe = unsafe_calls(cond)
            if not cond or problems or unsafe:
                why = problems[0] if problems else (f"it uses {', '.join(unsafe)}" if unsafe else "the condition is empty")
                self.warnings.append(f"Your check on {q.id} was left out: {why}.")
                return []
            if c.kind == "must_be_true":
                out += [f"ok <- asked(quote({cond}))",
                        self._issue(q.id, names[0] if len(names) == 1 else f"{names[0]}..{names[-1]}",
                                    "base_mine %in% TRUE & ok %in% FALSE", f"Rule not met: {comment(cond, 60)}{tail}")]
                return out
            note = tail if c.note.strip() else ""
            out.append(f"ask_mine <- asked(quote({cond}))")
            for n in names:
                out += [f"x <- d[[{r_str(n)}]]",
                        self._issue(q.id, n, "ask_mine %in% TRUE & is_blank(x)", f"Blank but asked (your base){note}"),
                        self._issue(q.id, n, "ask_mine %in% FALSE & !is_blank(x)", f"Answered but not asked (your base){note}")]
            return out
        for n in names:
            out.append(f"x <- d[[{r_str(n)}]]")
            if c.kind == "valid_codes":
                if not c.codes:
                    self.warnings.append(f"Your check on {q.id} was left out: no codes were given.")
                    return []
                out.append(self._issue(q.id, n, f"!is_blank(x) & !(x %in% {r_codes(c.codes)})", f"Code not allowed{tail}"))
            elif c.kind == "range":
                if c.low is None or c.high is None or c.low > c.high:
                    self.warnings.append(f"Your check on {q.id} was left out: the range is not valid.")
                    return []
                lo, hi = r_num(c.low), r_num(c.high)
                out.append(self._issue(q.id, n, f"!is_blank(x) & (x < {lo} | x > {hi})", f"Outside the range {lo}-{hi}{tail}"))
            else:  # not_empty
                out.append(self._issue(q.id, n, "base_mine %in% TRUE & is_blank(x)", f"Blank but asked{tail}"))
        return out

    # ---------------------------------------------------------------- AI checks from the instructions
    def ai_checks(self, instructions: str) -> list[str]:
        payload = {
            "instructions": instructions,
            "questions": [q.model_dump() for q in self.input.questions if q.type != "DISPLAY"],
            "variables": [v.model_dump() for v in self.input.variables],
        }
        task = (
            "Write extra data-validation checks in R ONLY for what the instructions ask. Use these existing "
            "objects: d (data.frame of the data, values are codes), base-free helpers is_blank(x), "
            "asked(quote(condition)) and add_issue(question, variable, rows, issue) where rows is a logical "
            "vector. One check = one add_issue(...) call (you may compute a helper vector first). Use only "
            'variables listed in DATA. Reply as JSON: {"checks": [{"question": "...", "description": "...", '
            '"r": "..."}], "not_possible": ["instruction parts that cannot be checked, and why"]}'
        )
        answer = llm.ask_json(task, payload)
        known = set(self.vars) | {self.id_variable or ""}
        lines = ["", "# ---- EXTRA CHECKS FROM YOUR INSTRUCTIONS (written by the AI - please review) ----"]
        kept = 0
        for item in answer.get("checks", []) or []:
            code = str(item.get("r") or "").strip()
            about = comment(item.get("description") or item.get("question") or "", 80)
            problems = check_r(code)
            unsafe = unsafe_calls(code)
            unknown = sorted(n for n in names_used(code) - known if n not in ("vars", "picked", "grid", "same", "x", "n", "r"))
            if not code or problems or unsafe or unknown:
                why = problems or ([f"uses {', '.join(unsafe)}"] if unsafe else [f"unknown names {', '.join(unknown)}"] if unknown else ["empty"])
                self.warnings.append(f"An AI check was left out ({about}): {why[0]}.")
                continue
            lines += [f"# {about}", code]
            kept += 1
            self.checks += 1
        for part in answer.get("not_possible", []) or []:
            self.warnings.append(f"From your instructions, not checked: {comment(part, 160)}")
        if kept == 0:
            lines.append("# (no extra checks)")
        return lines

    # ---------------------------------------------------------------- the whole script
    def write(self, instructions: str, out_dir: Path) -> dict:
        body: list[str] = []
        sections = 0
        for q in self.input.questions:
            before = self.checks
            body += self.section(q)
            sections += self.checks > before

        extra: list[str] = []
        ai_used = False
        if instructions.strip():
            if llm.llm_available():
                try:
                    extra = self.ai_checks(instructions)
                    ai_used = True
                except llm.LlmError as e:
                    self.warnings.append(f"{e} Your instructions are listed at the top of the script instead.")
            else:
                self.warnings.append(llm.setup_hint() + " Your instructions are listed at the top of the script, but no checks were written from them.")

        study_checks = []
        if self.id_variable:
            study_checks = ["", "# ---- WHOLE FILE ----",
                            self._issue("ID", self.id_variable, "duplicated(ids) | duplicated(ids, fromLast = TRUE)", "Duplicate respondent id")]
        else:
            self.warnings.append("No respondent id variable found (e.g. CaseId); the report uses row numbers.")

        script = "\n".join(self._header(instructions, sections, ai_used) + study_checks + body + extra + self._footer()) + "\n"
        problems = check_r(script)
        if problems:
            self.warnings.append(f"The script check found: {problems[0]}")
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "validation.R").write_text(script, encoding="utf-8", newline="\n")
        return {"file": "validation.R", "sections": sections, "unclear": self.unclear, "warnings": self.warnings}

    def _header(self, instructions: str, sections: int, ai_used: bool) -> list[str]:
        lines = [
            "# ============================================================",
            f"# {self.input.study_name} - data validation script",
            f"# Made by Data Validation & Cleaning on {date.today().isoformat()}",
            f"# {len(self.input.questions)} questions, {sections} with checks, {self.checks} checks in total",
        ]
        if instructions.strip():
            lines.append("# Instructions from the user" + (" (used by the AI for the extra checks at the end):" if ai_used else ":"))
            lines += [f"#   {comment(line, 120)}" for line in instructions.strip().splitlines() if line.strip()]
        lines += [
            "# Review before running. Runs in your own R environment only.",
            "# ============================================================",
            "",
            "# ---- SETTINGS ----",
            'data_file   <- ""   # leave blank to pick the .sav file in a dialog',
            'report_file <- ""   # leave blank: <data file>_validation_report.xlsx next to the data file',
            f"id_variable <- {r_str(self.id_variable or '')}",
            "",
            "# ---- LIBRARIES AND DATA ----",
            'for (p in c("haven", "writexl")) if (!requireNamespace(p, quietly = TRUE)) install.packages(p)',
            "library(haven)",
            "library(writexl)",
            'if (data_file == "") data_file <- file.choose()',
            'if (report_file == "") report_file <- sub("\\\\.sav$", "_validation_report.xlsx", data_file, ignore.case = TRUE)',
            "raw <- read_sav(data_file, user_na = TRUE)          # keep 77 / 98 / 99 as codes",
            "d <- as.data.frame(lapply(raw, function(x) as.vector(zap_labels(x, user_na = TRUE))),",
            "                   stringsAsFactors = FALSE, check.names = FALSE)",
            "ids <- if (id_variable %in% names(d)) d[[id_variable]] else seq_len(nrow(d))",
            "",
            "# ---- HELPERS ----",
            "issues <- list()",
            "add_issue <- function(question, variable, rows, issue) {",
            "  rows <- which(rows %in% TRUE)",
            "  if (length(rows) > 0) {",
            '    value <- if (variable %in% names(d)) as.character(d[[variable]][rows]) else ""',
            "    issues[[length(issues) + 1]] <<- data.frame(Id = ids[rows], Question = question, Variable = variable,",
            "                                               Issue = issue, Value = value, stringsAsFactors = FALSE)",
            "  }",
            "}",
            'is_blank <- function(x) is.na(x) | (is.character(x) & trimws(x) == "")',
            "asked <- function(condition) {   # TRUE = asked, FALSE = not asked, NA = base could not be worked out",
            "  result <- tryCatch(eval(condition, d), error = function(e) {",
            '    message("Base not checked: ", deparse(condition), " (", conditionMessage(e), ")")',
            "    NA",
            "  })",
            "  rep_len(as.logical(result), nrow(d))",
            "}",
        ]
        return lines

    @staticmethod
    def _footer() -> list[str]:
        return [
            "",
            "# ---- OUTPUT ----",
            "all_issues <- if (length(issues) > 0) do.call(rbind, issues) else",
            "  data.frame(Id = character(), Question = character(), Variable = character(), Issue = character(), Value = character())",
            "if (nrow(all_issues) > 0) {",
            "  summary <- aggregate(Id ~ Question + Variable + Issue, data = all_issues, FUN = length)",
            '  names(summary)[4] <- "Cases"',
            "} else {",
            "  summary <- data.frame(Question = character(), Variable = character(), Issue = character(), Cases = integer())",
            "}",
            "write_xlsx(list(Summary = summary, Issues = all_issues), report_file)",
            'cat("Done.", nrow(all_issues), "problems written to", report_file, "\\n")',
        ]


def find_id_variable(names: list[str]) -> str | None:
    """The respondent id variable of the data file, e.g. CaseId, RESPID."""
    lower = {n.lower(): n for n in names}
    for wanted in ID_NAMES:
        if wanted in lower:
            return lower[wanted]
    return None
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext, llm_input: LlmInput, instructions: str, custom_checks: list[CustomCheck] | None = None) -> ValidationResult:
    """The ONLY function the routes call for step 4. Keep its name, inputs and output.
    custom_checks is optional (the checks added on Logic & R); leave it out and nothing changes."""
    id_variable = find_id_variable(read_metadata(job.data_path).names()) if job.data_path else None   # names only
    output = ValidationScriptWriter(llm_input, id_variable, custom_checks).write(instructions, job.scripts_dir)

    script_path = job.scripts_dir / output["file"]
    return ValidationResult(
        job_id=job.job_id,
        script=OutputFile(name=script_path.name, size_bytes=script_path.stat().st_size),
        sections=output["sections"],
        used_instructions=bool(instructions.strip()),
        unclear=[UnclearItem(**item) for item in output["unclear"]],
        warnings=output["warnings"],
        placeholder=False,
    )
