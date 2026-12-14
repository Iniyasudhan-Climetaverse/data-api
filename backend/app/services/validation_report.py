"""
Reads the validation report that validation.R writes in R (<data file>_validation_report.xlsx)
and offers cleaning actions per problem.

    read_report(path)          -> list of problems, grouped by question + variable + issue,
                                  each with the respondent ids it was found for
    choices_for(issue, q)      -> the actions a person can pick for that kind of problem
                                  (the first one is the default)

The respondent ids stay on the server (inputs/cleaning_issues.json) for the cleaning itself.
They are never sent to the AI.
"""
from __future__ import annotations

import re
from pathlib import Path

from openpyxl import load_workbook

from app.core.errors import BadRequestError
from app.models.question import Question

REQUIRED = ["Id", "Question", "Variable", "Issue"]

# The actions, written the way a person reads them.
BLANK = "Set to blank"
KEEP = "Keep as it is"
FLAG = "Flag only (no change)"
CLIP = "Set to the nearest end of the range"
DROP_DUPLICATE = "Drop the later duplicate"
SET_CODE = "Set to {code}"           # filled with a special code, e.g. "Set to 98 (REFUSED)"


def _id_text(value) -> str:
    """Ids as text, the same for 10006, 10006.0 and "10006"."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).strip()


def read_report(path: Path) -> list[dict]:
    """The problems in the report, grouped. Raises BadRequestError if it is not a validation report."""
    try:
        book = load_workbook(path, read_only=True, data_only=True)
    except Exception as e:
        raise BadRequestError(f"The validation report could not be opened: {e}") from e
    try:
        if "Issues" not in book.sheetnames:
            raise BadRequestError("This is not a validation report from validation.R: it has no sheet 'Issues'.")
        rows = book["Issues"].iter_rows(values_only=True)
        header = [str(c).strip() if c is not None else "" for c in next(rows, [])]
        missing = [c for c in REQUIRED if c not in header]
        if missing:
            raise BadRequestError(f"The sheet 'Issues' needs the columns {', '.join(REQUIRED)} (missing: {', '.join(missing)}).")
        col = {name: header.index(name) for name in REQUIRED}

        groups: dict[str, dict] = {}
        for row in rows:
            if row is None or all(c in (None, "") for c in row):
                continue
            question, variable, issue = (str(row[col[c]] or "").strip() for c in ("Question", "Variable", "Issue"))
            if not issue:
                continue
            key = f"{question}|{variable}|{issue}"
            group = groups.setdefault(key, {"key": key, "question_id": question, "variable": variable, "issue": issue, "ids": []})
            group["ids"].append(_id_text(row[col["Id"]]))
    finally:
        book.close()
    if not groups:
        raise BadRequestError("The validation report has no problems in its 'Issues' sheet: there is nothing to clean.")
    return list(groups.values())


def choices_for(issue: str, question: Question | None) -> list[str]:
    """Actions that make sense for this kind of problem. The first is the default."""
    text = issue.lower()
    specials = [c for c in (question.special_codes if question else [])][:4]
    labels = {}
    if question:
        labels = {o.code: o.label for o in question.options}

    def set_codes() -> list[str]:
        out = []
        for code in specials:
            code_text = str(int(code)) if isinstance(code, float) and code.is_integer() else str(code)
            label = labels.get(code)
            out.append(SET_CODE.format(code=f"{code_text} ({label})" if label else code_text))
        return out

    if "duplicate" in text:
        return [FLAG, DROP_DUPLICATE]
    if "answered but not asked" in text or "selected but not asked" in text:
        return [BLANK, KEEP, FLAG]
    if "outside the range" in text:
        return [BLANK, CLIP, KEEP] + set_codes()
    if "code not allowed" in text:
        return [BLANK, KEEP] + set_codes()
    if "blank but asked" in text or "nothing selected" in text:
        return [FLAG] + set_codes()
    if "more than" in text and "selected" in text:
        return [FLAG, BLANK]
    if "straightlining" in text or "same answer" in text:
        return [FLAG, BLANK]
    return [FLAG, BLANK, KEEP]


def code_of(action: str) -> float | None:
    """'Set to 98 (REFUSED)' -> 98.0; None for other actions."""
    m = re.match(r"^Set to (-?\d+(?:\.\d+)?)\b", action)
    return float(m.group(1)) if m else None
