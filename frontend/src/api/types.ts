// TypeScript copies of the backend's Pydantic models (backend/app/models/).
// If a backend model changes, change the matching type here.

// ---------------------------------------------------------------- enums.py
export type StepName = 'upload' | 'mapping' | 'json' | 'validation' | 'ambiguity' | 'cleaning';
// not_started -> (step runs) -> ready -> (user clicks Next, API 27) -> done.  An earlier change -> stale.
export type StepStatus = 'not_started' | 'ready' | 'done' | 'stale';

/** True when the step has up-to-date results to show (it ran, Next clicked or not). */
export function hasResults(status: StepStatus): boolean {
  return status === 'ready' || status === 'done';
}
export type FileKind = 'questionnaire' | 'data' | 'rules' | 'other';
export type QuestionType = 'SR' | 'MR' | 'NUM' | 'OE' | 'GRID' | 'GRID_MR' | 'DISPLAY' | 'UNKNOWN';
export type JsonKind = 'questionnaire' | 'sav_metadata';

export const QUESTION_TYPES: { value: QuestionType; label: string }[] = [
  { value: 'SR', label: 'SR - single response' },
  { value: 'MR', label: 'MR - multi response' },
  { value: 'NUM', label: 'NUM - number' },
  { value: 'OE', label: 'OE - open end' },
  { value: 'GRID', label: 'GRID - one answer per row' },
  { value: 'GRID_MR', label: 'GRID_MR - many answers per row' },
  { value: 'DISPLAY', label: 'DISPLAY - text only, no data' },
  { value: 'UNKNOWN', label: 'UNKNOWN - not decided' },
];

// ---------------------------------------------------------------- question.py
export interface AnswerOption {
  code: number | string;
  label: string;
}

export interface Question {
  id: string;
  order: number;
  text: string;
  type: QuestionType;
  variables: string[];
  base: string;
  options: AnswerOption[];          // valid answers
  special_codes: number[];          // don't know / refused / skipped, e.g. [77, 98, 99]
  valid_range: number[] | null;     // [low, high] for number questions
  max_choices: number | null;       // most answers allowed
  warnings: string[];
  edited: boolean;
}

export interface QuestionUpdate {
  type?: QuestionType;
  variables?: string[];
  base?: string;
}

// ---------------------------------------------------------------- results.py
export interface OutputFile {
  name: string;
  size_bytes: number;
}

export interface UploadResult {
  job_id: string;
  kind: FileKind;
  file_name: string;
  size_bytes: number;
  summary: Record<string, string | number>;
  warnings: string[];
  placeholder: boolean;
}

export interface VariableInfo {
  name: string;
  label: string;
  used_by: string[];      // ids of the questions that use it now
}

export interface MappingResult {
  job_id: string;
  questions: Question[];
  warnings: string[];
  placeholder: boolean;
}

export interface JsonResult {
  job_id: string;
  files: OutputFile[];
  question_count: number;
  variable_count: number;
  warnings: string[];
  placeholder: boolean;
}

export interface UnclearItem {
  question_id: string;
  reason: string;
}

export interface ValidationResult {
  job_id: string;
  script: OutputFile;
  sections: number;
  used_instructions: boolean;
  unclear: UnclearItem[];
  warnings: string[];
  placeholder: boolean;
}

export interface AmbiguityItem {
  question_id: string;
  question_text: string;
  issue: string;
  suggestion: string;
  decision: string;
}

export interface AmbiguityResult {
  job_id: string;
  items: AmbiguityItem[];
  report: OutputFile;
  placeholder: boolean;
}

export interface CleaningChange {
  question_id: string;
  variable: string;
  action: string;
  cases_affected: number;
}

export interface CleaningResult {
  job_id: string;
  script: OutputFile;
  report: OutputFile;
  cleaned_data: OutputFile;
  changes: CleaningChange[];
  used_instructions: boolean;
  warnings: string[];
  placeholder: boolean;
}

// ---------------------------------------------------------------- job.py
export interface UploadedFile {
  kind: FileKind;
  original_name: string;
  stored_path: string;
  size_bytes: number;
  uploaded_at: string;
  summary: Record<string, string | number>;   // what step 1 found, e.g. { respondents: 300 }
  warnings: string[];
}

export interface Job {
  id: string;
  study_name: string;
  created_at: string;
  steps: Record<StepName, StepStatus>;
  questionnaire: UploadedFile | null;
  data: UploadedFile | null;
  rules: UploadedFile | null;
  other_files: UploadedFile[];
  mapping: MappingResult | null;
  json_result: JsonResult | null;
  validation_instructions: string;
  custom_checks: CustomCheck[];               // checks added on Logic & R (API 31)
  validation_result: ValidationResult | null;
  ambiguity_result: AmbiguityResult | null;
  cleaning_instructions: string;
  cleaning_result: CleaningResult | null;
  cleaning_report: UploadedFile | null;       // the validation report from R (API 28)
  cleaning_issues: CleaningIssue[];           // its problems, with the action chosen (API 29)
}

export type CheckKind = 'valid_codes' | 'range' | 'not_empty' | 'asked_if' | 'must_be_true';

/** One check the person added to a question (API 31). Only codes, numbers and R conditions - no respondent data. */
export interface CustomCheckCreate {
  question_id: string;
  kind: CheckKind;
  variable: string;               // '' = every variable of the question
  codes: (number | string)[];
  low: number | null;
  high: number | null;
  condition: string;
  note: string;
}
export interface CustomCheck extends CustomCheckCreate {
  id: string;
}

export interface CleaningIssue {
  key: string;            // "question|variable|issue"
  question_id: string;
  variable: string;       // one variable, or "Q3_1..Q3_5"
  issue: string;
  cases: number;
  choices: string[];      // actions that make sense here (first = default)
  action: string;         // the action chosen
}

export interface Instructions {
  text: string;
}
