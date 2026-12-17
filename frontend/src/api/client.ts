// ALL calls to the backend live in this file: one function per API.
// The numbers match "# ===== API n" in backend/app/api/routes.py and docs/API_USAGE.md.
//
// Every function throws an ApiError when the backend answers with an error.
// ApiError.message is the backend's {"detail": "..."} text, ready to show to a person.

import type {
  AmbiguityResult, CleaningResult, Instructions, Job, JsonKind, JsonResult,
  CustomCheck, CustomCheckCreate, MappingResult, Question, QuestionUpdate, StepName, UploadResult, ValidationResult, VariableInfo,
} from './types';

const BASE = '/api';

// Keep the same as MAX_UPLOAD_BYTES in backend/.env (1 GB). Checked before uploading.
export const MAX_UPLOAD_BYTES = 1024 * 1024 * 1024;

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

// ---------------------------------------------------------------- small helpers
async function errorFrom(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    return new ApiError(res.status, typeof body.detail === 'string' ? body.detail : res.statusText);
  } catch {
    return new ApiError(res.status, `Server error ${res.status}`);
  }
}

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(BASE + path, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Is the backend running?');
  }
  if (!res.ok) throw await errorFrom(res);
  return res.json() as Promise<T>;
}

async function callText(path: string): Promise<string> {
  const res = await fetch(BASE + path);
  if (!res.ok) throw await errorFrom(res);
  return res.text();
}

/** Download a file: asks the backend, then saves it with the name the backend gives. */
async function download(path: string): Promise<void> {
  const res = await fetch(BASE + path);
  if (!res.ok) throw await errorFrom(res);
  const match = (res.headers.get('content-disposition') ?? '').match(/filename="?([^"]+)"?/);
  const link = document.createElement('a');
  link.href = URL.createObjectURL(await res.blob());
  link.download = match ? match[1] : 'download';
  link.click();
  URL.revokeObjectURL(link.href);
}

/** Upload files with a progress callback (0-100). fetch() cannot report upload progress, so this uses XMLHttpRequest. */
function upload<T>(path: string, field: string, files: File[], onProgress: (percent: number) => void): Promise<T> {
  return new Promise((resolve, reject) => {
    const form = new FormData();
    files.forEach((f) => form.append(field, f));

    const xhr = new XMLHttpRequest();
    xhr.open('POST', BASE + path);
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onload = () => {
      let body: { detail?: string } = {};
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        /* not JSON */
      }
      if (xhr.status >= 200 && xhr.status < 300) resolve(body as T);
      else reject(new ApiError(xhr.status, body.detail ?? `Server error ${xhr.status}`));
    };
    xhr.onerror = () => reject(new ApiError(0, 'Cannot reach the server. Is the backend running?'));
    xhr.send(form);
  });
}

// ---------------------------------------------------------------- the APIs
const job = (id: string) => `/jobs/${id}`;

export const api = {
  // ===== Jobs
  health: () => call<{ status: string }>('GET', '/health'),                                   // API 1
  createJob: (studyName: string) => call<Job>('POST', '/jobs', { study_name: studyName }),     // API 2
  getJob: (id: string) => call<Job>('GET', job(id)),                                          // API 3
  deleteJob: (id: string) => call<{ deleted: string }>('DELETE', job(id)),                    // API 4

  // ===== Step 1 - Upload (one file each, except "other" which takes several)
  uploadQuestionnaire: (id: string, file: File, onProgress: (p: number) => void) =>           // API 5
    upload<UploadResult>(`${job(id)}/files/questionnaire`, 'file', [file], onProgress),
  uploadData: (id: string, file: File, onProgress: (p: number) => void) =>                    // API 6
    upload<UploadResult>(`${job(id)}/files/data`, 'file', [file], onProgress),
  uploadRules: (id: string, file: File, onProgress: (p: number) => void) =>                   // API 7
    upload<UploadResult>(`${job(id)}/files/rules`, 'file', [file], onProgress),
  uploadOther: (id: string, files: File[], onProgress: (p: number) => void) =>                // API 8
    upload<UploadResult[]>(`${job(id)}/files/other`, 'files', files, onProgress),

  // ===== Step 2 - Check questions
  listQuestions: (id: string) => call<MappingResult>('GET', `${job(id)}/questions`),          // API 9
  getQuestion: (id: string, qid: string) =>                                                    // API 10
    call<Question>('GET', `${job(id)}/questions/${encodeURIComponent(qid)}`),
  listVariables: (id: string) => call<VariableInfo[]>('GET', `${job(id)}/variables`),         // API 30
  updateQuestion: (id: string, qid: string, changes: QuestionUpdate) =>                        // API 11
    call<Question>('PATCH', `${job(id)}/questions/${encodeURIComponent(qid)}`, changes),

  // ===== Step 3 - Create JSON
  createJson: (id: string) => call<JsonResult>('POST', `${job(id)}/json`),                    // API 12
  getJsonText: (id: string, kind: JsonKind) => callText(`${job(id)}/json/${kind}/text`),      // API 13
  downloadJson: (id: string, kind: JsonKind) => download(`${job(id)}/json/${kind}/download`), // API 14

  // ===== Step 4 - Data validation
  saveValidationInstructions: (id: string, text: string) =>                                    // API 15
    call<Instructions>('PUT', `${job(id)}/validation/instructions`, { text }),
  addCheck: (id: string, body: CustomCheckCreate) =>                                           // API 31
    call<CustomCheck>('POST', `${job(id)}/checks`, body),
  removeCheck: (id: string, checkId: string) =>                                                 // API 32
    call<{ removed: string }>('DELETE', `${job(id)}/checks/${encodeURIComponent(checkId)}`),
  generateValidation: (id: string) => call<ValidationResult>('POST', `${job(id)}/validation/generate`), // API 16
  getValidationScript: (id: string) => callText(`${job(id)}/validation/script/text`),         // API 17
  downloadValidationScript: (id: string) => download(`${job(id)}/validation/script/download`), // API 18

  // ===== Step 5 - Ambiguity list
  getAmbiguities: (id: string) => call<AmbiguityResult>('GET', `${job(id)}/ambiguities`),     // API 19
  downloadAmbiguities: (id: string) => download(`${job(id)}/ambiguities/download`),           // API 20

  // ===== Step 6 - Data cleaning
  saveCleaningInstructions: (id: string, text: string) =>                                      // API 21
    call<Instructions>('PUT', `${job(id)}/cleaning/instructions`, { text }),
  generateCleaning: (id: string) => call<CleaningResult>('POST', `${job(id)}/cleaning/generate`), // API 22
  getCleaningScript: (id: string) => callText(`${job(id)}/cleaning/script/text`),             // API 23
  downloadCleaningScript: (id: string) => download(`${job(id)}/cleaning/script/download`),    // API 24
  downloadCleaningReport: (id: string) => download(`${job(id)}/cleaning/report/download`),    // API 25
  downloadCleanedData: (id: string) => download(`${job(id)}/cleaning/data/download`),         // API 26

  // ===== Any step - the user clicked "Next" (or "Finish" on step 6): mark the step done
  completeStep: (id: string, step: StepName) => call<Job>('POST', `${job(id)}/steps/${step}/complete`),  // API 27

  // ===== Step 6 - the validation report from R and the action per problem
  uploadValidationReport: (id: string, file: File, onProgress: (p: number) => void) =>         // API 28
    upload<Job>(`${job(id)}/cleaning/report`, 'file', [file], onProgress),
  saveCleaningActions: (id: string, actions: Record<string, string>) =>                        // API 29
    call<Job>('PUT', `${job(id)}/cleaning/actions`, { actions }),
};
