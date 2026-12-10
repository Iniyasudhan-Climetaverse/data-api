"""
STEP 3 - CREATE JSON

Writes 2 files into job.json_dir:
    questionnaire.json   the reviewed questions from step 2 (id, text, type, variables, base)
    sav_metadata.json    the data file's variables: name, label, type, value labels

RULE: these files hold questions, variable names and labels ONLY.
      NEVER respondent answers. Steps 4 and 6 send them to the LLM.

    Input : job (JobContext) - uses job.data_path, job.json_dir
            questions        - the reviewed questions (step 2, with a person's edits)
    Output: JsonResult
"""
from __future__ import annotations

import json
from pathlib import Path

from app.models.job import JobContext
from app.models.question import Question
from app.models.results import JsonResult, OutputFile


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class DummyJsonBuilder:
    """
    PLACEHOLDER. questionnaire.json is made from the questions it gets.
    sav_metadata.json is SAMPLE metadata (the .sav file is not opened).
    """

    # Sample value labels for the DEMO study
    SCALE5 = {"1": "Strongly disagree", "2": "Disagree", "3": "Neither", "4": "Agree", "5": "Strongly agree"}
    VALUE_LABELS = {
        "S1": {"1": "Male", "2": "Female", "3": "Other"},
        "Q1": {"1": "Excellent", "2": "Good", "3": "Fair", "4": "Poor"},
        "Q2": {"1": "Never", "2": "1-2 times", "3": "3-5 times", "4": "More than 5 times"},
        "Q10": {"1": "Yes", "2": "No", "3": "Not sure"},
        "MODE_START": {"1": "CATI", "2": "CAWI"},
        "QUAL": {"1": "Qualified Complete", "2": "Not Qualified", "3": "In progress"},
    }
    # Variables in the data that belong to no question
    SYSTEM_VARIABLES = [
        ("CaseId", "Respondent id", "numeric"),
        ("MODE_START", "Interview mode", "numeric"),
        ("QUAL", "Qualification status", "numeric"),
        ("Duration", "Interview length in minutes", "numeric"),
        ("Q5_ORDM1", "Q5 statement order", "numeric"),
        ("RAN_SPLIT", "Random split", "numeric"),
    ]

    def build(self, study_name: str, questions: list[dict], data_path: Path, out_dir: Path) -> dict:
        # ---- questionnaire.json
        questionnaire = {"study": study_name, "questions": questions}

        # ---- sav_metadata.json (names and labels only)
        variables = [{"name": n, "label": label, "type": t, "value_labels": self.VALUE_LABELS.get(n, {})}
                     for n, label, t in self.SYSTEM_VARIABLES]
        for q in questions:
            for name in q["variables"]:
                variables.append({
                    "name": name,
                    "label": f"{q['id']}. {q['text']}",
                    "type": "string" if q["type"] == "OE" else "numeric",
                    "value_labels": self._value_labels(q, name),
                })
        sav_metadata = {"study": study_name, "file": data_path.name if data_path else "", "variables": variables}

        # ---- write both files
        out_dir.mkdir(parents=True, exist_ok=True)
        self._write(out_dir / "questionnaire.json", questionnaire)
        self._write(out_dir / "sav_metadata.json", sav_metadata)

        warnings = [f"{q['id']}: type is still UNKNOWN." for q in questions if q["type"] == "UNKNOWN"]
        return {
            "files": ["questionnaire.json", "sav_metadata.json"],
            "variable_count": len(variables),
            "warnings": warnings,
        }

    def _value_labels(self, question: dict, variable: str) -> dict:
        if question["type"] == "GRID":
            return self.SCALE5
        if question["type"] == "MR":
            return {"0": "Not selected", "1": "Selected"}
        return self.VALUE_LABELS.get(variable, {})

    @staticmethod
    def _write(path: Path, content: dict) -> None:
        path.write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext, questions: list[Question]) -> JsonResult:
    """The ONLY function the routes call for step 3. Keep its name, inputs and output."""
    question_dicts = [q.model_dump(mode="json", exclude={"warnings", "edited"}) for q in questions]
    output = DummyJsonBuilder().build(job.study_name, question_dicts, job.data_path, job.json_dir)  # later: real class

    return JsonResult(
        job_id=job.job_id,
        files=[OutputFile(name=name, size_bytes=(job.json_dir / name).stat().st_size) for name in output["files"]],
        question_count=len(questions),
        variable_count=output["variable_count"],
        warnings=output["warnings"],
        placeholder=True,                              # later: False
    )
