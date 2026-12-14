"""
STEP 3 - CREATE JSON

Writes 2 files into job.json_dir, for any study:
    questionnaire.json   the reviewed questions from step 2 (with a person's edits):
                         id, text, type, variables, base, answer options, special codes, range, most answers
    sav_metadata.json    every variable of the data file: name, label, type, value labels, missing codes,
                         which question it belongs to, and its role (answer / system / helper / personal)

RULE: these files hold questions, variable names and labels ONLY. NEVER respondent answers:
      the data file is read with read_metadata(), which does not load any answers.
      Steps 4 and 6 build the AI's input from these files (services/llm_input.py).

    Input : job (JobContext) - uses job.data_path, job.json_dir
            questions        - the reviewed questions (step 2, with a person's edits)
    Output: JsonResult
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from app.models.job import JobContext
from app.models.question import Question
from app.models.results import JsonResult, OutputFile
from app.services.sav_reader import SavMeta, read_metadata

# Same reminders as step 1/2: names of helper variables and of variables with personal details.
HELPER_RE = re.compile(
    r"(_ORD[A-Z]*\d*|_RAN[DO]*\d*|_PR|_SKIP\d*|_DUM\d*|_TIMER?\d*|_FLAG\d*|_ORDER\d*|_ROT\d*|_SHOWN?\d*|_DISP\d*)$",
    re.IGNORECASE,
)
PERSONAL_RE = re.compile(r"e-?mail|phone|address|first_?name|last_?name|surname|\bdob\b|birth|\bip\b|zip", re.IGNORECASE)
R_WORDS = {"c", "is", "na", "is.na", "in", "TRUE", "FALSE", "NA", "ALL"}


def _key(code) -> str:
    """JSON keys are text: 1.0 -> "1", 2.5 -> "2.5", "A" -> "A"."""
    if isinstance(code, float) and code.is_integer():
        return str(int(code))
    return str(code)


def _number(value):
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class JsonBuilder:
    """Turns the reviewed questions + the data file's metadata into the two JSON files."""

    def build(self, study_name: str, questions: list[Question], meta: SavMeta, out_dir: Path) -> dict:
        names = set(meta.names())
        owner = {name: q.id for q in questions for name in q.variables}

        # ---- questionnaire.json
        questionnaire = {
            "study": study_name,
            "question_count": len(questions),
            "questions": [
                {
                    "id": q.id,
                    "order": q.order,
                    "text": q.text,
                    "type": q.type.value,
                    "variables": q.variables,
                    "base": q.base,
                    "options": [{"code": _number(o.code), "label": o.label} for o in q.options],
                    "special_codes": [_number(c) for c in q.special_codes],
                    "valid_range": [_number(x) for x in q.valid_range] if q.valid_range else None,
                    "max_choices": q.max_choices,
                    "checked_by_person": q.edited,
                }
                for q in questions
            ],
        }

        # ---- sav_metadata.json (metadata only)
        variables = []
        for v in meta.variables:
            if v.name in owner:
                role = "answer"
            elif HELPER_RE.search(v.name):
                role = "helper"
            elif PERSONAL_RE.search(v.name):
                role = "personal"
            else:
                role = "system"
            variables.append({
                "name": v.name,
                "label": v.label,
                "type": v.type,
                "value_labels": {_key(code): str(label) for code, label in v.value_labels.items()},
                "missing_values": [_number(c) for c in v.missing_values],
                "measure": v.measure,
                "format": v.format,
                "question": owner.get(v.name),
                "role": role,
            })
        sav_metadata = {"study": study_name, "file": meta.file_name, "cases": meta.cases, "variables": variables}

        out_dir.mkdir(parents=True, exist_ok=True)
        self._write(out_dir / "questionnaire.json", questionnaire)
        self._write(out_dir / "sav_metadata.json", sav_metadata)

        return {
            "files": ["questionnaire.json", "sav_metadata.json"],
            "variable_count": len(variables),
            "warnings": self._warnings(questions, names),
        }

    @staticmethod
    def _warnings(questions: list[Question], names: set[str]) -> list[str]:
        """Things that would make the validation script wrong. Shown on the Script tab."""
        out = []
        for q in questions:
            if q.type.value == "UNKNOWN":
                out.append(f"{q.id}: the type is still not decided.")
            if q.type.value != "DISPLAY" and not q.variables:
                out.append(f"{q.id}: no data variable, so it cannot be checked.")
            wrong = [n for n in q.variables if n not in names]
            if wrong:
                out.append(f"{q.id}: {', '.join(wrong)} not in the data file.")
            if q.base != "ALL":
                used = {w for w in re.findall(r"\b[A-Za-z_][A-Za-z0-9_.]*\b", q.base)
                        if w not in R_WORDS and not w.isdigit()}
                missing = sorted(used - names)
                if missing:
                    out.append(f"{q.id}: the base uses {', '.join(missing)}, which is not in the data file.")
        return out

    @staticmethod
    def _write(path: Path, content: dict) -> None:
        path.write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext, questions: list[Question]) -> JsonResult:
    """The ONLY function the routes call for step 3. Keep its name, inputs and output."""
    meta = read_metadata(job.data_path)                  # metadata only: no answers
    output = JsonBuilder().build(job.study_name, questions, meta, job.json_dir)

    return JsonResult(
        job_id=job.job_id,
        files=[OutputFile(name=name, size_bytes=(job.json_dir / name).stat().st_size) for name in output["files"]],
        question_count=len(questions),
        variable_count=output["variable_count"],
        warnings=output["warnings"],
        placeholder=False,
    )
