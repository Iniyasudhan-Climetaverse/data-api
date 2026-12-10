# NORC DVC – Data Validation & Cleaning (backend)

FastAPI + Pydantic backend for the 6-step DVC workflow, and its UI in `frontend/` (see `frontend/README.md`).

```
STEP 1 Upload files  ->  STEP 2 Check questions  ->  STEP 3 Create JSON
  ->  STEP 4 Data validation (validation.R)  ->  STEP 5 Ambiguity list  ->  STEP 6 Data cleaning
```

Each step needs the one before it. The logic of every step is a **placeholder (Dummy class)** for now.
The real classes will be pasted into the step files later (see "Plugging in a real class").

## Folders and files

```
norc-dvc-project/
  README.md                       this file
  backend/
    main.py                       starts the server (wires settings -> ApiContext -> routes)
    requirements.txt              Python packages
    .env.example                  settings template (copy to .env)
    pytest.ini                    test settings
    app/
      config.py                   Settings: every environment variable is read here
      core/errors.py              BadRequestError 400 / NotFoundError 404 / ConflictError 409
      api/routes.py               ALL endpoints, each under "# ===== API n: NAME ====="
      models/
        enums.py                  StepName, StepStatus, FileKind, QuestionType, JsonKind (fixed value lists)
        question.py               Question, QuestionUpdate
        llm.py                    LlmInput: the ONLY data an LLM may get (questions, names, labels)
        results.py                one Result model per step (UploadResult ... AmbiguityResult)
        job.py                    Job, UploadedFile, Instructions, JobContext
      services/
        jobs.py                   JobStore: job folders on disk + step status rules
        uploads.py                save_upload(): safe file saving (type, size, signature)
        llm_input.py              build_llm_input(): step 3 JSON -> LlmInput (never opens the .sav)
      steps/                      ONE FILE PER STEP  <- real logic gets pasted here
        upload.py                 step 1
        mapping.py                step 2
        json_builder.py           step 3
        validation.py             step 4
        ambiguity.py              step 5 (runs in the same call as step 4)
        cleaning.py               step 6
    tests/
      conftest.py                 shared test setup (temporary DATA_DIR, sample files)
      test_step1_upload.py        step 1 tests
      test_step2_mapping.py       step 2 tests
      test_step3_json.py          step 3 tests
      test_step4_validation.py    step 4 + 5 logic tests
      test_step5_ambiguity.py     step 5 endpoint tests
      test_step6_cleaning.py      step 6 tests + a full run of all 6 steps
  frontend/                       the UI (Vite + React + TypeScript + Mantine), see frontend/README.md
  docs/API_USAGE.md               every endpoint, with curl examples
  sample_data/                    FICTIONAL demo study (never put real client data here)
    DEMO_Questionnaire.docx       questionnaire           (step 1, required)
    DEMO_Data.sav                 data file, 300 cases    (step 1, required)
    DEMO_Rules.xlsx               validation rules        (step 1, optional)
    DEMO_Other.csv                other source file       (step 1, optional)
    PLANTED_ERRORS.txt            errors planted in DEMO_Data.sav on purpose
  tools/make_sample_inputs.py     rebuilds DEMO_Rules.xlsx and DEMO_Other.csv
```

## Run it (Windows, Python 3.11+)

```
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python main.py                    # http://127.0.0.1:8000/docs
```
Behind a company proxy, if pip shows `CERTIFICATE_VERIFY_FAILED`, use:
`pip install --use-feature=truststore -r requirements.txt` (uses the Windows certificate store).

Run the tests (from `backend/`): `python -m pytest -q`

## How a request flows

```
routes.py                      services/jobs.py               steps/<step>.py
---------                      ----------------               ---------------
1 load job          ------->   store.get(job_id)
2 check prev. step  ------->   store.require_step(...)    (409 if not done / stale)
3 run the step      ------------------------------------>   run(job_context, ...) -> <Step>Result
4 save              ------->   store.mark_done / save
5 return the result
```

## Where each job's files go

```
DATA_DIR/jobs/<job_id>/
  job.json     status of each step, uploaded files, ...
  inputs/      questionnaire.docx, data.sav, rules.xlsx, other/<files>
  json/        step 3
  scripts/     step 4 and 6 (.R)
  reports/     step 5 and 6 (.xlsx)
  outputs/     step 6 cleaned .sav
```

## Step status

| Status | Meaning |
|---|---|
| `not_started` | never run |
| `ready` | run, results are there, waiting for the user to click **Next** |
| `done` | the user clicked **Next** (API 27): confirmed and up to date |
| `stale` | had results, but an earlier input changed: run it again |

* **Only the Next button marks a step `done`** (API 27, `POST /api/jobs/{id}/steps/{step}/complete`; "Finish job" on step 6).
* A step whose previous step is not `done` returns **409** with a message naming that step.
* A step's own results can be shown and downloaded while it is `ready` or `done`.
* Any upload or question edit marks steps 3–6 `stale`.
* Step 1 is `ready` once the questionnaire **and** the data file are uploaded.
* Step 2 runs on its own at that moment (`ready`), and again when either of those two is uploaded again (edits are then lost).
* Editing a question puts step 2 back to `ready`: click Next on step 2 again.
* Step 5 runs in the same call as step 4 (API 16).
* Saving validation instructions marks steps 4–6 `stale`; saving cleaning instructions marks step 6 `stale`.

## The LLM never sees respondent data

Steps 4 and 6 get an `LlmInput` (question text, variable names, labels), built from the step 3 JSON
by `services/llm_input.py`. Only the fields listed in `models/llm.py` survive; anything else is dropped.

## Plugging in a real class

Every file in `backend/app/steps/` looks like this:

```python
# ======== PASTE REAL CLASS BELOW THIS LINE ========
class DummyUpload:            # placeholder
    ...
# ======== PASTE REAL CLASS ABOVE THIS LINE ========

def run(job: JobContext, ...) -> UploadResult:
    output = DummyUpload().check(...)       # <- change only this call
    return UploadResult(..., placeholder=True)   # <- and set placeholder=False
```

### Every step's run() (do not change these lines)

| File | run() | Returns | Writes |
|---|---|---|---|
| `upload.py` | `run(job, kind, path, original_name)` | `UploadResult` | – |
| `mapping.py` | `run(job)` | `MappingResult` | – |
| `json_builder.py` | `run(job, questions)` | `JsonResult` | `json/questionnaire.json`, `json/sav_metadata.json` |
| `validation.py` | `run(job, llm_input, instructions)` | `ValidationResult` | `scripts/validation.R` |
| `ambiguity.py` | `run(job, llm_input, validation)` | `AmbiguityResult` | `reports/ambiguities.xlsx` |
| `cleaning.py` | `run(job, llm_input, instructions, ambiguities)` | `CleaningResult` | `scripts/cleaning.R`, `reports/cleaning_report.xlsx`, `outputs/cleaned.sav` |

`job` is a `JobContext` (folders + uploaded file paths). `llm_input` is an `LlmInput` (no respondent data).

### Steps

1. Paste the real class between the two PASTE lines (delete the Dummy class if you like).
2. Inside `run()`, call the new class instead of the Dummy.
3. Keep `run()`'s name, inputs and Result model the same, and set `placeholder=False`.
4. Run the tests: `python -m pytest -q`.

Routes never import the classes, so nothing else changes.
