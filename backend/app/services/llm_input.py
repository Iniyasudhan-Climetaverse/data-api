"""
build_llm_input() - makes the LlmInput (see app/models/llm.py) from the step 3 JSON files.

This is the ONE place that decides what an LLM may see:
question text, variable names and labels. It never opens the data (.sav) file.

If the real step 3 class writes a different JSON layout, change only this file.
"""
from __future__ import annotations

import json
import re

from app.core.errors import ConflictError
from app.models.job import JobContext
from app.models.llm import LlmInput, LlmQuestion, LlmVariable


def build_llm_input(job: JobContext) -> LlmInput:
    questionnaire_file = job.json_dir / "questionnaire.json"
    metadata_file = job.json_dir / "sav_metadata.json"
    if not questionnaire_file.is_file() or not metadata_file.is_file():
        raise ConflictError("The JSON files are missing. Please run Step 3 (Create JSON) again.")

    questionnaire = json.loads(questionnaire_file.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_file.read_text(encoding="utf-8"))

    questions = questionnaire.get("questions", [])

    # Only the variables the questions use, plus the ones named in a base (routing).
    # Variables with personal details (role "personal", e.g. e-mail, phone) are never sent.
    wanted = {name for q in questions for name in q.get("variables", [])}
    for q in questions:
        wanted.update(re.findall(r"\b[A-Za-z_][A-Za-z0-9_.]*\b", q.get("base", "")))
    variables = [v for v in metadata.get("variables", []) if v.get("name") in wanted and v.get("role") != "personal"]

    # model_validate keeps only the fields listed in LlmQuestion / LlmVariable; anything else is dropped.
    return LlmInput(
        study_name=job.study_name,
        questions=[LlmQuestion.model_validate(q) for q in questions],
        variables=[LlmVariable.model_validate(v) for v in variables],
    )
