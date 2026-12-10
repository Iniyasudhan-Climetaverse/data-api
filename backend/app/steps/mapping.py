"""
STEP 2 - CHECK QUESTIONS (MAPPING)

Reads the questionnaire (.docx) and the data file (.sav) and finds, for every question:
    type       SR, MR, NUM, OE, GRID, GRID_MR, DISPLAY or UNKNOWN
    variables  the data variables that hold its answers
    base       who is asked the question ("ALL" = everyone)
A person then reviews and edits the questions (API 11).

    Input : job (JobContext) - uses job.questionnaire_path, job.data_path, job.rules_path (may be None)
    Output: MappingResult

Runs on its own as soon as the questionnaire and the data file are both uploaded
(and again whenever one of them is uploaded again).
"""
from __future__ import annotations

from app.models.enums import QuestionType
from app.models.job import JobContext
from app.models.question import Question
from app.models.results import MappingResult


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class DummyMapping:
    """
    PLACEHOLDER. Does not open the files. Returns the questions of the DEMO study
    (sample_data/DEMO_Questionnaire.docx) as a plain list of dicts.
    """

    @staticmethod
    def grid_vars(question_id: str) -> list[str]:
        """Q5 -> ["Q5_1", "Q5_2", "Q5_3", "Q5_4"]"""
        return [f"{question_id}_{i}" for i in range(1, 5)]

    def map_questions(self, questionnaire_path, data_path, rules_path=None) -> dict:
        grid_vars = self.grid_vars
        questions = [
            {"id": "INTRO", "text": "Thank you for taking part in this health study.",
             "type": "DISPLAY", "variables": [], "base": "ALL"},
            {"id": "S1", "text": "What is your gender?",
             "type": "SR", "variables": ["S1"], "base": "ALL"},
            {"id": "AGE", "text": "What is your age?",
             "type": "NUM", "variables": ["AGE"], "base": "ALL"},
            {"id": "Q1", "text": "How would you rate your overall health?",
             "type": "SR", "variables": ["Q1"], "base": "ALL"},
            {"id": "Q2", "text": "How often did you visit a clinic last year?",
             "type": "SR", "variables": ["Q2"], "base": "Q1 %in% c(1, 2)"},
            {"id": "Q3", "text": "Which of these services did you use? Select up to 3.",
             "type": "MR", "variables": [f"Q3_{i}" for i in range(1, 6)], "base": "ALL"},
            {"id": "Q4", "text": "How many prescriptions do you take in a month?",
             "type": "NUM", "variables": ["Q4"], "base": "AGE >= 40 & AGE <= 99"},
            {"id": "Q5", "text": "Please rate your agreement with each statement about booking.",
             "type": "GRID", "variables": grid_vars("Q5"), "base": "ALL"},
            {"id": "Q6", "text": "Please rate your agreement with each statement about the clinic.",
             "type": "GRID", "variables": grid_vars("Q6"), "base": "ALL"},
            {"id": "Q7", "text": "Please rate your agreement with each statement about the doctor.",
             "type": "GRID", "variables": grid_vars("Q7"), "base": "ALL"},
            {"id": "Q8", "text": "Please rate your agreement with each statement about the pharmacy.",
             "type": "GRID", "variables": grid_vars("Q8"), "base": "ALL"},
            {"id": "Q9", "text": "Why did you rate your health that way?",
             "type": "OE", "variables": ["Q9"], "base": "Q1 %in% c(3, 4)"},
            {"id": "Q10", "text": "Would you use the online booking tool?",
             "type": "SR", "variables": ["Q10"], "base": "MODE_START == 2",
             "warnings": ["Base 'SHOW IF CAWI' was read as MODE_START == 2. Please check."]},
            {"id": "Q11", "text": "Anything else you would like to tell us?",
             "type": "UNKNOWN", "variables": [], "base": "ALL",
             "warnings": ["No question type tag found.", "No data variable found for this question."]},
        ]
        return {
            "questions": questions,
            "warnings": ["Variables Q5_ORDM1, RAN_SPLIT are in the data but not in any question (sample warning)."],
        }
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext) -> MappingResult:
    """The ONLY function the routes call for step 2. Keep its name, inputs and output."""
    output = DummyMapping().map_questions(job.questionnaire_path, job.data_path, job.rules_path)  # later: real class

    questions = []
    for order, q in enumerate(output["questions"], start=1):
        questions.append(Question(
            id=q["id"],
            order=order,
            text=q.get("text", ""),
            type=QuestionType(q.get("type", "UNKNOWN")),
            variables=q.get("variables", []),
            base=q.get("base", "ALL"),
            warnings=q.get("warnings", []),
        ))

    return MappingResult(
        job_id=job.job_id,
        questions=questions,
        warnings=output.get("warnings", []),
        placeholder=True,                              # later: False
    )
