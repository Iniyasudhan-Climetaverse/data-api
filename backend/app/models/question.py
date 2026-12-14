"""
Question - one question of the questionnaire, as found in step 2 (mapping).

A person reviews each question and can change its type, its data variables and its base.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.enums import QuestionType


class AnswerOption(BaseModel):
    code: float | str                         # 1, 2, 98 ... (as stored in the data file)
    label: str = ""                           # "Excellent"


class Question(BaseModel):
    id: str                                   # question number, e.g. "Q3"
    order: int                                # position in the questionnaire (1, 2, 3 ...)
    text: str = ""                            # question wording
    type: QuestionType = QuestionType.UNKNOWN
    variables: list[str] = Field(default_factory=list)   # data (.sav) variables, e.g. ["Q3_1", "Q3_2"]
    base: str = "ALL"                         # who is asked. "ALL" = everyone, else a condition, e.g. "Q1 %in% c(1, 2)"
    options: list[AnswerOption] = Field(default_factory=list)   # valid answers (value labels / questionnaire list)
    special_codes: list[float] = Field(default_factory=list)    # don't know / refused / skipped codes, e.g. [77, 98, 99]
    valid_range: list[float] | None = None    # [low, high] for number questions, e.g. [0, 100]
    max_choices: int | None = None            # most answers allowed in a multi-choice question
    warnings: list[str] = Field(default_factory=list)    # things the person should look at
    edited: bool = False                      # True once a person changed it (API 11)


class QuestionUpdate(BaseModel):
    """Body of PATCH /api/jobs/{job_id}/questions/{question_id}. Send only what you want to change."""
    type: QuestionType | None = None
    variables: list[str] | None = None
    base: str | None = None
