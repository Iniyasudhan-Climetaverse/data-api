"""
Pydantic models (the shapes of the data the API sends and stores).

    enums.py      StepName, StepStatus, FileKind, QuestionType (fixed lists of values)
    question.py   Question, QuestionUpdate
    results.py    one Result model per step (UploadResult, MappingResult, ...)
    job.py        Job, UploadedFile, JobContext
"""
