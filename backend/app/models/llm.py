"""
LlmInput - the ONLY data an LLM may ever get.

It holds question text, variable names and labels. NEVER respondent answers.
Steps 4 and 6 get an LlmInput instead of the data file, so the LLM part of a step
cannot see respondent data even by mistake.

Built by services/llm_input.py from the step 3 JSON files. Any field that is not listed
below is dropped while building, so nothing extra can slip in.
"""
from __future__ import annotations

from pydantic import BaseModel, Field


class LlmOption(BaseModel):
    code: float | int | str
    label: str = ""


class LlmQuestion(BaseModel):
    id: str
    text: str = ""
    type: str = "UNKNOWN"
    variables: list[str] = Field(default_factory=list)
    base: str = "ALL"
    options: list[LlmOption] = Field(default_factory=list)       # answer list from the questionnaire / labels
    special_codes: list[float | int] = Field(default_factory=list)
    valid_range: list[float | int] | None = None
    max_choices: int | None = None


class LlmVariable(BaseModel):
    name: str
    label: str = ""
    type: str = ""
    value_labels: dict[str, str] = Field(default_factory=dict)   # code -> label, e.g. {"1": "Male"}
    missing_values: list[float | int | str] = Field(default_factory=list)


class LlmInput(BaseModel):
    study_name: str
    questions: list[LlmQuestion] = Field(default_factory=list)
    variables: list[LlmVariable] = Field(default_factory=list)
