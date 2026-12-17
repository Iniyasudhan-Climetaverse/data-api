# NORC DVC – Data Validation & Cleaning

Upload a questionnaire (.docx) and a data file (.sav). The app links every question to its data
variables, writes a validation script (`validation.R`), lists the questions a person must decide,
and cleans the data (cleaned `.sav`, cleaning report, `cleaning.R`).
FastAPI backend in `backend/`, React UI in `frontend/` (see `frontend/README.md`).

```
STEP 1 Upload files  ->  STEP 2 Check questions  ->  STEP 3 Create JSON
  ->  STEP 4 Data validation (validation.R)  ->  STEP 5 Ambiguity list  ->  STEP 6 Data cleaning
```

Every step works for **any** questionnaire and data file (nothing is written for one study).
The AI (Azure OpenAI / Dentsu gateway, or OpenAI) is optional and only ever gets question text, variable names and labels:
**never respondents' answers**.

---

## 1. Install (once)

You need **Python 3.11+** and **Node.js 18+**. Optional: **R** (to run the scripts the app makes).

```
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env

cd ..\frontend
npm install
```

* Company network and pip shows `CERTIFICATE_VERIFY_FAILED`? Use
  `pip install --use-feature=truststore -r requirements.txt`.
* The AI (optional): open `backend\.env` and set the Dentsu gateway details, with the same names as the Dentsu `.env`
  (the block can be pasted as it is). Without a key everything still works with rules only.
  ```
  OPENAI_API_KEY=...the client key...
  DEPLOYMENT="gpt-4.1-mini"
  END_POINT="https://ai-api-dev.dentsu.com/"
  OPENAI_API_VERSION='2024-10-21'
  ```
  `END_POINT` filled = the Dentsu gateway (model = `DEPLOYMENT`). `END_POINT` empty = plain OpenAI (model = `OPENAI_MODEL`).
* Never commit `backend\.env`; it is in `.gitignore`.

## 2. Start (every time) – two terminals

```
Terminal 1:  cd backend   then  .venv\Scripts\activate   then  python main.py      (API on http://127.0.0.1:8000)
Terminal 2:  cd frontend  then  npm run dev                                          (app on http://localhost:5173)
```
After changing `backend\.env` or backend code, stop the backend (Ctrl+C) and start it again.

## 3. Check the whole flow in the app, with the sample files

Use the fictional files in `sample_data\`. `PLANTED_ERRORS.txt` lists the mistakes hidden in the data on purpose.

| # | Where | Do this | You should see |
|---|---|---|---|
| 1 | Start page | Type a study name, e.g. `Health_W1`, click **Start study** | Data validation → **Files** |
| 2 | Files | Questionnaire: **Choose file** → `DEMO_Questionnaire.docx`. Data file → `DEMO_Data.sav` | "12 questions found …" and "300 respondents · 34 variables …" under the files |
| 3 | Files | Optional: rules `DEMO_Rules.xlsx`, other `DEMO_Other.csv`. Click **Go to mapping** | Files ✓ |
| 4 | Mapping | Look at the table: every question has its variable(s) and **Mapped** | 12 questions, 0 to check. Click **Go to Logic & R** |
| 5 | Logic & R | Click questions on the left. Open **Q3** | "1 GP visit … 5 Mental health", "Up to 3 answers", 5 variables. Add your own check with **Add a check** (valid codes, range, not empty, asked if, must be true), then click **Go to script** |
| 6 | Script | Optional: type instructions in **Instructions for the AI**, click **Save instructions** | "Saved · used in the next script" |
| 7 | Script | Click **Generate validation script** | `validation.R` shown, with a part per question (`# ---- Q2: …`) |
| 8 | Script | **Download script**, the JSON files and (if listed) the ambiguity list. Click **Go to data cleaning** | Data cleaning opens |
| 9 | Data cleaning · Files | Optional: upload the `DEMO_Data_validation_report.xlsx` that `validation.R` wrote in R (section 4). Click **Go to cleaning actions** | "82 problems · 31 groups · 11 questions" under the file |
| 10 | Cleaning actions | One row per problem with its cases. Pick an action, e.g. AGE "Outside the range 18-99" → **Set to the nearest end of the range** (saved at once). Without a report: the default rules are used | each choice is saved; **Go to script** |
| 11 | Cleaning Script | Optional instructions, then **Generate cleaning script** | `cleaning.R`, **Cleaning report** and **Cleaned data** with sizes |
| 12 | Cleaning Script | Download all three, click **Finish job** | Start page shows the study as **Finished** |

### What the outputs should contain (sample files)

| File | Check |
|---|---|
| `<study>_questionnaire.json` | 12 questions; AGE has `"valid_range": [18, 99]`; Q10 base `MODE_START == 2` |
| `<study>_sav_metadata.json` | 34 variables with labels and value labels, **no answers**; each has a role (answer / system / helper / personal) |
| `<study>_validation.R` | Run it in R (RStudio: open, **Source**, pick `DEMO_Data.sav`). It writes `DEMO_Data_validation_report.xlsx` |
| `DEMO_Data_validation_report.xlsx` | Sheet **Summary** / **Issues**: AGE outside 18-99 (2), Q1 code not allowed, Q2 answered but not asked, Q3 more than 3 selected, Q10 answered but not asked, duplicate ids if any … (see `PLANTED_ERRORS.txt`) |
| `<study>_cleaning_report.xlsx` | **Changes** (what was set to blank and how many cases), **Flags** (looked at, not changed), **Not cleaned**, **Info** |
| `<study>_cleaned.sav` | Open in SPSS or R: case 10012 Q1 blank, 10002 Q2 blank, 10016 Q10 blank; AGE of 10006 / 10008 blank (default) or 18 / 99 ("nearest end of the range" chosen). Labels and value labels unchanged |
| `<study>_cleaning.R` | The same cleaning as R code, to repeat or adapt it |

### With your own files
Same steps. Large files are fine (up to 1 GB). Expect: reading a large questionnaire ~10 s, the cleaning
of a large data file (e.g. 15,000 cases × 2,000 variables) about 2 minutes. Questions marked **Check**
on Mapping, and the ambiguity list, show what a person still has to decide.

---

## 4. Run the R scripts

**Install R (once):** `winget install RProject.R` (or https://cran.r-project.org → Download R for Windows → base).
Optional editor: `winget install Posit.RStudio`.

**Make `Rscript` work in PowerShell (once)** - change `4.6.2` to the version you installed
(see `C:\Program Files\R\`), then open a NEW PowerShell window:
```
[Environment]::SetEnvironmentVariable("Path", $env:Path + ";C:\Program Files\R\R-4.6.2\bin", "User")
Rscript --version
```
Without that, call it with the full path: `& "C:\Program Files\R\R-4.6.2\bin\Rscript.exe" --version`.

**Install the 2 packages the scripts use (once)** - into your own R library (no admin rights needed):
```
Rscript -e "lib <- Sys.getenv('R_LIBS_USER'); dir.create(lib, recursive = TRUE, showWarnings = FALSE); install.packages(c('haven','writexl'), lib = lib, repos = 'https://cloud.r-project.org')"
Rscript -e "library(haven); library(writexl); cat('OK\n')"
```
(`'lib' is not writable` means you skipped the `lib = ...` part. Company network SSL error: add
`options(download.file.method='wininet');` at the start of the first command.)

**Run them**
* RStudio: open `<study>_validation.R`, click **Source**, pick the .sav file. Same for `<study>_cleaning.R`.
* Terminal: in each script set `data_file <- "D:/R-test/DEMO_Data.sav"` (forward slashes), then
  ```
  cd D:\R-test
  Rscript <study>_validation.R      -> "Done. NN problems written to ..._validation_report.xlsx"
  Rscript <study>_cleaning.R        -> "Done. Cleaned file: ..._cleaned.sav"
  ```
Checked on 2026-12-12 with R 4.6.2: both scripts run, the report finds every planted error, and the
R-cleaned file is identical to the app's cleaned file.

## How each step works

| Step | File | What it does |
|---|---|---|
| 1 Upload | `steps/upload.py` | Opens the file and reports what is in it (questions found, respondents, variables, warnings). The .sav is read for its **metadata only**. |
| 2 Mapping | `steps/mapping.py` | Finds the questions (`services/questionnaire_parser.py`: ids, type tags `[SP] [MP] [NUMBOX ACCEPT a-b] …`, routing `SHOW IF …`, answer lists), links them to variables (exact, `Q3_1…`, `QC1C1…`, `QA7_S1…`; helper variables like `_ORDC`, `_RAN` left out), reads valid / special codes from the value labels, turns routing into R. The AI only fills what is still open. |
| 3 JSON | `steps/json_builder.py` | Writes `questionnaire.json` and `sav_metadata.json` (names, labels, value labels, roles). |
| 4 Validation | `steps/validation.py` | Writes `validation.R`: blank but asked, answered but not asked, codes, ranges, multi-choice counts, straightlining, duplicate ids. The AI adds checks from your instructions; each is tested first (brackets, unsafe commands, unknown names). |
| 5 Ambiguity | `steps/ambiguity.py` | Lists what step 4 could not check, with a suggestion, in `ambiguities.xlsx`. |
| 6 Cleaning | `steps/cleaning.py` | **With the validation report** (from R, uploaded on Data cleaning · Files): does the action chosen for each problem, for exactly the respondents the report lists (`services/validation_report.py`). **Without it**: cleans the data in Python (`services/r_eval.py` reads the R conditions exactly like R): blanks answers not asked, codes not allowed, values outside the range; flags (does not change) blank-but-asked and too many choices; skips questions on the ambiguity list. Writes the cleaned .sav, the report and `cleaning.R`. |

To support a new questionnaire layout, add a pattern to `ID_PATTERNS` or a tag to `TYPE_TAGS` in
`services/questionnaire_parser.py`. To change a step, edit the class between the
`PASTE REAL CLASS` lines of its file; keep `run()`'s name, inputs and Result model.

## The AI never sees respondent data

* `services/llm.py` is the only place that calls the AI (Dentsu gateway when `END_POINT` is set, else OpenAI).
* Steps 4 and 6 get an `LlmInput` built by `services/llm_input.py` from the step 3 JSON: the questions, the
  variables they use, their labels. Variables with personal details (e-mail, phone, names …) are never sent.
* Only step 6 opens the answers (`sav_reader.read_data`), for the cleaning itself, never for a prompt.
* AI suggestions are always marked ("suggested by the AI", "written by the AI – please review").

## Folders and files

```
backend/
  main.py                       starts the server
  requirements.txt              Python packages
  .env.example                  settings template (copy to .env)
  app/
    config.py                   every setting (.env) is read here
    api/routes.py               ALL endpoints, each under "# ===== API n: NAME ====="
    models/                     enums, question, llm (what the AI may see), results, job
    services/
      jobs.py                   job folders on disk + step status rules
      uploads.py                safe file saving (type, size, signature)
      docx_reader.py            any .docx -> lines (text, colour, style, tables)
      sav_reader.py             .sav metadata (no answers); answers only for cleaning; writes the cleaned .sav
      questionnaire_parser.py   finds the questions in any layout (patterns at the top)
      llm.py                    the only AI call (Azure / Dentsu gateway or OpenAI)
      llm_input.py              what the AI may see
      r_check.py                quick checks of R code (brackets, quotes, unsafe commands)
      r_eval.py                 evaluates R conditions in Python, like R
      validation_report.py      reads the validation report from R; the actions per problem
    steps/                      ONE FILE PER STEP (see the table above)
frontend/                       the UI (client mockup look), see frontend/README.md
docs/API_USAGE.md               every endpoint, with curl examples
sample_data/                    FICTIONAL demo study (never put real client data here)
tools/                          make_sample_inputs.py, extract_mockup_assets.py
```

Each job lives in `backend/data/jobs/<job_id>/` (`inputs/`, `json/`, `scripts/`, `reports/`, `outputs/`).
`backend/data/` holds client files: it is in `.gitignore`, never commit it.

## Step status

| Status | Meaning |
|---|---|
| `not_started` | never run |
| `ready` | run, results are there, waiting for the user to click **Go to …** (Next) |
| `done` | the user clicked **Go to …** (API 27): confirmed and up to date |
| `stale` | had results, but an earlier input changed: run it again |

* Only the **Go to …** buttons mark a step `done`. A step whose previous step is not `done` returns **409**.
* Any upload or question edit makes steps 3–6 `stale`. Saving instructions makes their script `stale`.
* Step 2 runs on its own once both required files are uploaded; step 5 runs with step 4.

## Problems?

| You see | Do this |
|---|---|
| "The AI could not be used: … did not accept the key" | Check `OPENAI_API_KEY` in `backend\.env`, restart the backend |
| "… deployment … was not found" | Check `DEPLOYMENT`, `END_POINT` and `OPENAI_API_VERSION` |
| "… could not be reached (network, VPN or firewall)" | Connect to the company network / VPN; `truststore` is installed for company certificates |
| `CERTIFICATE_VERIFY_FAILED` during `pip install` | `pip install --use-feature=truststore -r requirements.txt` |
| A question shows **Check** / **Not in data** | Fix its type, variables or base on **Logic & R**, then generate again |
| R says a package is missing | The scripts install `haven` and `writexl` themselves; allow it once |
