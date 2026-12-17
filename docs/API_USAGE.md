# API usage guide

Base URL (local): `http://127.0.0.1:8000/api`  ·  Try it in the browser: `http://127.0.0.1:8000/docs`

All endpoints are in `backend/app/api/routes.py`, under `# ===== API n: NAME =====`. The numbers here match.

**Errors** always look like `{"detail": "message you can show to a person"}`:
`400` bad input (wrong file type, empty file) · `404` job or question not found ·
`409` steps done in the wrong order (the message names the missing step) · `500` unexpected.
A bad request body (for example an unknown question type) is also a `400` with a readable `detail`.

`placeholder` is `false` for every step now (all steps use their real class). `true` would mean a stand-in class.

| # | Method and path | Step | What it does |
|---|---|---|---|
| 1 | `GET /health` | – | Server is running |
| 2 | `POST /jobs` | Jobs | Create a job |
| 3 | `GET /jobs/{job_id}` | Jobs | Job + status of each step |
| 4 | `DELETE /jobs/{job_id}` | Jobs | Delete the job and its files |
| 5 | `POST /jobs/{job_id}/files/questionnaire` | 1 | Upload questionnaire `.docx` (required) |
| 6 | `POST /jobs/{job_id}/files/data` | 1 | Upload data `.sav` (required) |
| 7 | `POST /jobs/{job_id}/files/rules` | 1 | Upload validation rules `.xlsx` (optional) |
| 8 | `POST /jobs/{job_id}/files/other` | 1 | Upload other source files `.sav`/`.csv` (optional, several) |
| 9 | `GET /jobs/{job_id}/questions` | 2 | All questions (type, variables, base) |
| 10 | `GET /jobs/{job_id}/questions/{question_id}` | 2 | One question |
| 11 | `PATCH /jobs/{job_id}/questions/{question_id}` | 2 | Change a question's type, variables or base |
| 12 | `POST /jobs/{job_id}/json` | 3 | Create questionnaire.json and sav_metadata.json |
| 13 | `GET /jobs/{job_id}/json/{kind}/text` | 3 | JSON as plain text (copy) |
| 14 | `GET /jobs/{job_id}/json/{kind}/download` | 3 | Download the JSON file |
| 15 | `PUT /jobs/{job_id}/validation/instructions` | 4 | Save optional instructions for the LLM |
| 16 | `POST /jobs/{job_id}/validation/generate` | 4 (+5) | Generate validation.R (and the ambiguity list) |
| 17 | `GET /jobs/{job_id}/validation/script/text` | 4 | validation.R as plain text (copy) |
| 18 | `GET /jobs/{job_id}/validation/script/download` | 4 | Download validation.R |
| 19 | `GET /jobs/{job_id}/ambiguities` | 5 | The ambiguity list (JSON) |
| 20 | `GET /jobs/{job_id}/ambiguities/download` | 5 | Download ambiguities.xlsx |
| 21 | `PUT /jobs/{job_id}/cleaning/instructions` | 6 | Save optional instructions for the LLM |
| 22 | `POST /jobs/{job_id}/cleaning/generate` | 6 | Generate cleaning.R, cleaning report and cleaned .sav |
| 23 | `GET /jobs/{job_id}/cleaning/script/text` | 6 | cleaning.R as plain text (copy) |
| 24 | `GET /jobs/{job_id}/cleaning/script/download` | 6 | Download cleaning.R |
| 25 | `GET /jobs/{job_id}/cleaning/report/download` | 6 | Download the cleaning report .xlsx |
| 26 | `GET /jobs/{job_id}/cleaning/data/download` | 6 | Download the cleaned .sav |

---

## API 1 · Health
`GET /api/health` → `{"status": "ok"}`

## API 2 · Create job
`POST /api/jobs`  body `{"study_name": "DEMO"}` (optional, default `STUDY`; characters other than letters,
digits, `_ . -` become `_`). Returns a **Job**:

```json
{
  "id": "6450c5e50b81",
  "study_name": "DEMO",
  "created_at": "2026-12-10T09:30:00+00:00",
  "steps": {"upload": "not_started", "mapping": "not_started", "json": "not_started",
            "validation": "not_started", "ambiguity": "not_started", "cleaning": "not_started"},
  "questionnaire": null, "data": null, "rules": null, "other_files": []
}
```

## API 3 · Get job
`GET /api/jobs/{job_id}` → the Job above. Each uploaded file looks like
`{"kind": "data", "original_name": "DEMO_Data.sav", "stored_path": "inputs/data.sav", "size_bytes": 94855, "uploaded_at": "..."}`.

## API 4 · Delete job
`DELETE /api/jobs/{job_id}` → `{"deleted": "<job_id>"}`

## API 27 · Complete a step (the user clicked "Next")
`POST /api/jobs/{job_id}/steps/{step}/complete` (no body), `step` = `upload`, `mapping`, `json`,
`validation`, `ambiguity` or `cleaning` → the Job, with that step `done`.

A step that runs only becomes `ready`. It becomes `done` **only** through this call
(the UI calls it from the **Next** button, and from **Finish job** on step 6):

```
not_started --(step runs)--> ready --(API 27, "Next")--> done
ready / done --(an earlier input changes)--> stale --(step runs again)--> ready
```

`409` when the step has not run, is `stale`, or the step before it is not `done` yet.
The next step's work needs this step `done`; showing or downloading this step's own results only needs `ready`.

## APIs 5–8 · Step 1, upload files
Form upload (`multipart/form-data`). Field name `file` (APIs 5–7) or `files`, repeatable (API 8).

| API | Accepts | Saved as |
|---|---|---|
| 5 questionnaire | `.docx` | `inputs/questionnaire.docx` |
| 6 data | `.sav` | `inputs/data.sav` |
| 7 rules | `.xlsx` | `inputs/rules.xlsx` |
| 8 other | `.sav`, `.csv` | `inputs/other/<file name>` (same name again = replaced) |

Uploading again replaces the old file. Every upload marks steps 3–6 `stale`.
Step 1 becomes `ready` when both the questionnaire and the data file are uploaded, and `done` after API 27.

Returns an **UploadResult** (API 8 returns a list of them):
```json
{"job_id": "6450c5e50b81", "kind": "data", "file_name": "DEMO_Data.sav", "size_bytes": 94855,
 "summary": {"variables": 58, "respondents": 300}, "warnings": [], "placeholder": false}
```

### Try it with curl (from the `norc-dvc-project` folder, Git Bash)
```bash
API=http://127.0.0.1:8000/api
JOB=$(curl -s -X POST $API/jobs -H "Content-Type: application/json" -d '{"study_name":"DEMO"}' | python -c "import sys,json;print(json.load(sys.stdin)['id'])")
curl -F "file=@sample_data/DEMO_Questionnaire.docx" $API/jobs/$JOB/files/questionnaire
curl -F "file=@sample_data/DEMO_Data.sav"           $API/jobs/$JOB/files/data
curl -F "file=@sample_data/DEMO_Rules.xlsx"         $API/jobs/$JOB/files/rules
curl -F "files=@sample_data/DEMO_Other.csv"         $API/jobs/$JOB/files/other
curl $API/jobs/$JOB                                  # "upload": "ready"
curl -X POST $API/jobs/$JOB/steps/upload/complete    # Next -> "upload": "done"
```

---

## Step 2 · Check questions (mapping)

Step 2 **runs on its own** right after an upload of the questionnaire or the data file, once both are there.
Uploading one of them again re-runs it, and **manual edits are lost**. Uploading rules or other files keeps them.
Before step 1 is done, APIs 9–11 return `409 "Step 1 (Upload files) is not done yet. ..."`.

**Question types:** `SR` single response · `MR` multi response · `NUM` number · `OE` open end ·
`GRID` grid, one answer per row · `GRID_MR` grid, many answers per row · `DISPLAY` text only, no data ·
`UNKNOWN` the script could not decide (a person must set it).

**Base:** who is asked. `ALL` = everyone, otherwise a condition such as `Q1 %in% c(1, 2)`.

### API 9 · List questions
`GET /api/jobs/{job_id}/questions` → a **MappingResult**:
```json
{
  "job_id": "6450c5e50b81",
  "questions": [
    {"id": "Q2", "order": 5, "text": "How often did you visit a clinic last year?", "type": "SR",
     "variables": ["Q2"], "base": "Q1 %in% c(1, 2)", "warnings": [], "edited": false}
  ],
  "warnings": ["Variables Q5_ORDM1, RAN_SPLIT are in the data but not in any question ."],
  "placeholder": false
}
```

### API 10 · Get one question
`GET /api/jobs/{job_id}/questions/{question_id}` → one **Question** (as above). Unknown id → `404`.

### API 11 · Update one question
`PATCH /api/jobs/{job_id}/questions/{question_id}`, JSON body with **only the fields to change**:

| Field | Type | Notes |
|---|---|---|
| `type` | one of the types above | |
| `variables` | list of strings | spaces trimmed, repeats removed, empty names → `400` |
| `base` | string | empty → `400` (use `ALL` for everyone) |

Returns the updated **Question** with `"edited": true`. Marks steps 3–6 `stale`. Step 2 keeps its status (questions are also edited on the Logic & R tab).

### Try it with curl
```bash
curl $API/jobs/$JOB/questions
curl $API/jobs/$JOB/questions/Q10
curl -X PATCH $API/jobs/$JOB/questions/Q11 -H "Content-Type: application/json" \
     -d '{"type": "OE", "variables": ["Q11"], "base": "ALL"}'
curl -X POST $API/jobs/$JOB/steps/mapping/complete    # Next
```

---

## Step 3 · Create JSON

Two files, made from the **reviewed** questions (step 2, with a person's edits) and the data file's metadata.
They hold questions, variable names and labels only, **never respondent answers**.

| `kind` | File | Content |
|---|---|---|
| `questionnaire` | `questionnaire.json` | `{"study", "questions": [{id, order, text, type, variables, base}]}` |
| `sav_metadata` | `sav_metadata.json` | `{"study", "file", "variables": [{name, label, type, value_labels}]}` |

Needs step 2 done, i.e. Next clicked (else `409 "Step 2 (Check questions) is not confirmed yet. ..."`).
Creating the JSON again marks steps 4–6 `stale`.

### API 12 · Create JSON
`POST /api/jobs/{job_id}/json` (no body) → a **JsonResult**:
```json
{"job_id": "caea3e756369",
 "files": [{"name": "questionnaire.json", "size_bytes": 3246}, {"name": "sav_metadata.json", "size_bytes": 8762}],
 "question_count": 14, "variable_count": 34,
 "warnings": [], "placeholder": false}
```

### API 13 · Get JSON as text (copy)
`GET /api/jobs/{job_id}/json/{kind}/text` → the file content as `text/plain`.
`409` when step 3 has not run or is `stale`. Unknown `kind` → `400`.

### API 14 · Download JSON
`GET /api/jobs/{job_id}/json/{kind}/download` → the file, saved as `<study>_<kind>.json` (e.g. `DEMO_questionnaire.json`).

### Try it with curl
```bash
curl -X POST $API/jobs/$JOB/json
curl $API/jobs/$JOB/json/questionnaire/text
curl -OJ $API/jobs/$JOB/json/sav_metadata/download      # saves DEMO_sav_metadata.json
curl -X POST $API/jobs/$JOB/steps/json/complete         # Next
```

---

## Step 4 · Data validation

Makes `validation.R`. The person runs it in R on their own laptop against the `.sav` file;
it writes `<data file>_validation_report.xlsx` with the errors it finds.

**What the LLM gets:** only an `LlmInput` = question text, variable names and labels, built from the
step 3 JSON by `backend/app/services/llm_input.py`. Never the `.sav` file, never respondent answers.

Needs step 3 done, i.e. Next clicked (else `409 "Step 3 (Create JSON) is not ... yet. ..."`).

### API 15 · Save validation instructions
`PUT /api/jobs/{job_id}/validation/instructions`  body `{"text": "Treat 98 as refused"}`
(optional, max 20 000 characters, `{"text": ""}` clears it) → `{"text": "..."}`.
Saved on the job (see `validation_instructions` in API 3) and used the next time API 16 runs.
Marks steps 4–6 `stale`.

### API 16 · Generate validation.R
`POST /api/jobs/{job_id}/validation/generate` (no body). Writes `scripts/validation.R`, then **also runs
step 5** (ambiguity list) in the same call. Marks steps 4 and 5 `ready`, step 6 `stale`.
Returns a **ValidationResult**:
```json
{"job_id": "e5471fd31b99",
 "script": {"name": "validation.R", "size_bytes": 8588},
 "sections": 12, "used_instructions": true,
 "unclear": [{"question_id": "Q11", "reason": "Type or data variables unknown, no checks written."}],
 "warnings": [], "placeholder": false}
```
`unclear` = the questions that go into the ambiguity list (step 5).

### API 17 · Get validation.R as text (copy)
`GET /api/jobs/{job_id}/validation/script/text` → `text/plain`. `409` when step 4 has not run or is `stale`.

### API 18 · Download validation.R
`GET /api/jobs/{job_id}/validation/script/download` → the file, saved as `<study>_validation.R`.

### Try it with curl
```bash
curl -X PUT $API/jobs/$JOB/validation/instructions -H "Content-Type: application/json" -d '{"text": "Treat 98 as refused"}'
curl -X POST $API/jobs/$JOB/validation/generate
curl $API/jobs/$JOB/validation/script/text
curl -OJ $API/jobs/$JOB/validation/script/download      # saves DEMO_validation.R
curl -X POST $API/jobs/$JOB/steps/validation/complete   # Next
```

---

## Step 5 · Ambiguity list

The questions the validation script could not decide on its own, for a person to decide.
There is **no separate "generate" call**: the list is made by API 16 together with validation.R.
So both endpoints need API 16 to have run (else `409 "Step 5 (Ambiguity list) is not done yet. ..."`),
and return `409 "... is out of date ..."` after any upload, question edit or new validation instructions.

Fixing a question in step 2 (API 11) and generating again (APIs 12 and 16) takes it off the list.

### API 19 · Get the ambiguity list
`GET /api/jobs/{job_id}/ambiguities` → an **AmbiguityResult**:
```json
{"job_id": "e5471fd31b99",
 "items": [{"question_id": "Q11", "question_text": "Anything else you would like to tell us?",
            "issue": "Type or data variables unknown, no checks written.",
            "suggestion": "Set the type and variables in step 2, or confirm the rule here (sample suggestion).",
            "decision": ""}],
 "report": {"name": "ambiguities.xlsx", "size_bytes": 5400},
 "placeholder": false}
```

### API 20 · Download ambiguities.xlsx
`GET /api/jobs/{job_id}/ambiguities/download` → the file, saved as `<study>_ambiguities.xlsx`.
Sheet `Ambiguities`, columns: Question · Question text · Issue · Suggestion · Decision (empty, for the person).

### Try it with curl
```bash
curl $API/jobs/$JOB/ambiguities
curl -OJ $API/jobs/$JOB/ambiguities/download            # saves DEMO_ambiguities.xlsx
curl -X POST $API/jobs/$JOB/steps/ambiguity/complete    # Next
```

---

## Step 6 · Data cleaning

Makes 3 files: `scripts/cleaning.R`, `reports/cleaning_report.xlsx`, `outputs/cleaned.sav`.
The LLM part only gets the `LlmInput` (question text, variable names, labels) and the instructions text.

Needs steps 4 and 5 done, i.e. Next clicked on both (else `409 "Step 4 (Data validation) is not ... yet. ..."`).
Questions still on the ambiguity list are not cleaned; they are listed in `warnings`.

`cleaned.sav` is the really cleaned data (same variables, labels and missing codes); the report counts the
real cases changed. Sheets: Changes, Flags (looked at, not changed), Not cleaned, Info.

### API 21 · Save cleaning instructions
`PUT /api/jobs/{job_id}/cleaning/instructions`  body `{"text": "Blank answers outside the base"}`
(optional, max 20 000 characters) → `{"text": "..."}`. Marks step 6 `stale`.

### API 22 · Generate cleaning outputs
`POST /api/jobs/{job_id}/cleaning/generate` (no body) → a **CleaningResult**:
```json
{"job_id": "162aacbe8803",
 "script": {"name": "cleaning.R", "size_bytes": 1045},
 "report": {"name": "cleaning_report.xlsx", "size_bytes": 5617},
 "cleaned_data": {"name": "cleaned.sav", "size_bytes": 94855},
 "changes": [{"question_id": "Q2", "variable": "Q2",
              "action": "Set to blank when not in base (Q1 %in% c(1, 2))", "cases_affected": 1}],
 "used_instructions": true,
 "warnings": ["Q10: still on the ambiguity list, not cleaned."],
 "placeholder": false}
```

### APIs 23–26 · Copy and downloads
All return `409` when step 6 has not run or is `stale`.

| API | Returns | Saved as |
|---|---|---|
| 23 `GET .../cleaning/script/text` | cleaning.R as `text/plain` | – |
| 24 `GET .../cleaning/script/download` | cleaning.R | `<study>_cleaning.R` |
| 25 `GET .../cleaning/report/download` | report, sheets `Changes` and `Info` | `<study>_cleaning_report.xlsx` |
| 26 `GET .../cleaning/data/download` | cleaned data | `<study>_cleaned.sav` |

### Try it with curl
```bash
curl -X PUT $API/jobs/$JOB/cleaning/instructions -H "Content-Type: application/json" -d '{"text": "Blank answers outside the base"}'
curl -X POST $API/jobs/$JOB/cleaning/generate
curl $API/jobs/$JOB/cleaning/script/text
curl -OJ $API/jobs/$JOB/cleaning/script/download        # DEMO_cleaning.R
curl -OJ $API/jobs/$JOB/cleaning/report/download        # DEMO_cleaning_report.xlsx
curl -OJ $API/jobs/$JOB/cleaning/data/download          # DEMO_cleaned.sav
curl -X POST $API/jobs/$JOB/steps/cleaning/complete     # Finish job
```

---

## Full run, all 6 steps (curl, from the `norc-dvc-project` folder)
```bash
API=http://127.0.0.1:8000/api
JOB=$(curl -s -X POST $API/jobs -H "Content-Type: application/json" -d '{"study_name":"DEMO"}' | python -c "import sys,json;print(json.load(sys.stdin)['id'])")
curl -F "file=@sample_data/DEMO_Questionnaire.docx" $API/jobs/$JOB/files/questionnaire   # step 1
curl -F "file=@sample_data/DEMO_Data.sav"           $API/jobs/$JOB/files/data            # step 1 (+ step 2 runs)
curl -X POST $API/jobs/$JOB/steps/upload/complete                                        # Next on step 1
curl $API/jobs/$JOB/questions                                                            # step 2
curl -X POST $API/jobs/$JOB/steps/mapping/complete                                       # Next on step 2
curl -X POST $API/jobs/$JOB/json                                                         # step 3
curl -X POST $API/jobs/$JOB/steps/json/complete                                          # Next on step 3
curl -X POST $API/jobs/$JOB/validation/generate                                          # step 4 (+ step 5)
curl -X POST $API/jobs/$JOB/steps/validation/complete                                    # Next on step 4
curl $API/jobs/$JOB/ambiguities                                                          # step 5
curl -X POST $API/jobs/$JOB/steps/ambiguity/complete                                     # Next on step 5
curl -X POST $API/jobs/$JOB/cleaning/generate                                            # step 6
curl -X POST $API/jobs/$JOB/steps/cleaning/complete                                      # Finish job
curl $API/jobs/$JOB                                                                      # every step "done"
```

---

## API 28 · Upload the validation report (optional, step 6)
`POST /api/jobs/{job_id}/cleaning/report` (form field `file`, `.xlsx`) → the Job.
The `<data file>_validation_report.xlsx` that `validation.R` wrote in R (sheet `Issues` with the columns
`Id, Question, Variable, Issue`). Its problems are grouped by question + variable + issue into
`job.cleaning_issues`, each with `cases`, the `choices` that make sense and the chosen `action` (the first
choice by default). Needs steps 4 and 5 done (else 409). Not a validation report → 400. Makes step 6 `stale`.
The respondent ids stay on the server (`inputs/cleaning_issues.json`) and are never sent to the AI.

```bash
curl -F "file=@DEMO_Data_validation_report.xlsx" $API/jobs/$JOB/cleaning/report
```

## API 29 · Choose the cleaning action per problem
`PUT /api/jobs/{job_id}/cleaning/actions` body `{"actions": {"<key>": "<action>"}}` → the Job.
`<key>` is `question|variable|issue` from `cleaning_issues`; `<action>` must be one of that problem's `choices`
(else 400). Makes step 6 `stale`. The next API 22 does exactly these actions, for exactly the respondents
in the report; without a report it uses the default rules.

| Problem | Choices (first = default) |
|---|---|
| Answered / selected but not asked | Set to blank · Keep as it is · Flag only |
| Outside the range | Set to blank · Set to the nearest end of the range · Keep as it is · Set to <special code> |
| Code not allowed | Set to blank · Keep as it is · Set to <special code> |
| Blank but asked / nothing selected | Flag only · Set to <special code> |
| More than N selected · straightlining | Flag only · Set to blank |
| Duplicate respondent id | Flag only · Drop the later duplicate |

```bash
curl -X PUT $API/jobs/$JOB/cleaning/actions -H "Content-Type: application/json" \
     -d '{"actions": {"AGE|AGE|Outside the range 18-99": "Set to the nearest end of the range"}}'
```

## API 30 · List the data file's variables
`GET /api/jobs/{job_id}/variables` → `[{"name": "Q1", "label": "...", "used_by": ["Q1"]}]`. Names and labels only
(never respondent data). Used by the searchable variable box on Mapping.

## API 31 · Add a check to a question
`POST /api/jobs/{job_id}/checks` → the check (with its `id`). The check is written inside that question's part of
`validation.R` the next time API 16 runs; makes steps 4-6 `stale`.

| `kind` | Needs | Reported as |
|---|---|---|
| `valid_codes` | `codes` | Code not allowed |
| `range` | `low`, `high` | Outside the range low-high |
| `not_empty` | nothing | Blank but asked |
| `asked_if` | `condition` (R) | Blank but asked / Answered but not asked (your base) |
| `must_be_true` | `condition` (R) | Rule not met: ... |

`variable` = one variable of the question, or blank for all of them. `note` (optional) is added to the issue text.
A condition is checked before it is saved: valid R, no unsafe calls, only names from the data file (else 400).

```bash
curl -X POST $API/jobs/$JOB/checks -H "Content-Type: application/json" \
     -d '{"question_id": "Q1", "kind": "valid_codes", "codes": [1, 2, 3, 4, 98]}'
```

## API 32 · Remove a check
`DELETE /api/jobs/{job_id}/checks/{check_id}` → `{"removed": "<check_id>"}`. Unknown id → 404. Makes steps 4-6 `stale`.
