// Helpers about questions, shared by the Mapping, Logic & R and Script tabs.

import type { Question, QuestionType } from '../../api/types';

export type MapStatus = 'mapped' | 'check' | 'nodata' | 'corrected';

/** Warnings about who is asked (the base / routing). They belong on Logic & R, not on Mapping. */
export function isRoutingWarning(w: string): boolean {
  return /^(Routing|Base) '/.test(w) || w.startsWith('The base uses');
}
export const mappingWarnings = (q: Question): string[] => q.warnings.filter((w) => !isRoutingWarning(w));
export const routingWarnings = (q: Question): string[] => q.warnings.filter(isRoutingWarning);

/**
 * The status shown in the Status column:
 *   Corrected   a person changed it
 *   Not in data no data variable (and not a display-only question)
 *   Check       the mapping step left a warning about the variable or the type (not about routing)
 *   Mapped      everything else
 * This is the Mapping tab's status. Routing is checked on Logic & R: see logicStatusOf.
 */
export function statusOf(q: Question): MapStatus {
  if (q.edited) return 'corrected';
  if (q.type !== 'DISPLAY' && q.variables.length === 0) return 'nodata';
  if (mappingWarnings(q).length > 0 || q.type === 'UNKNOWN') return 'check';
  return 'mapped';
}

/** The Logic & R tab's status: only the base / routing counts here. */
export function logicStatusOf(q: Question): MapStatus {
  if (q.edited) return 'corrected';
  return routingWarnings(q).length > 0 ? 'check' : 'mapped';
}

export const STATUS_TEXT: Record<MapStatus, string> = {
  mapped: 'Mapped',
  check: 'Check',
  nodata: 'Not in data',
  corrected: 'Corrected',
};

/** Questions that still need a person to look at them. */
export function toCheck(questions: Question[]): Question[] {
  return questions.filter((q) => statusOf(q) === 'check' || statusOf(q) === 'nodata');
}

export const TYPE_NAME: Record<QuestionType, string> = {
  SR: 'Single choice',
  MR: 'Multiple choice',
  NUM: 'Number',
  OE: 'Open text',
  GRID: 'Grid',
  GRID_MR: 'Grid, multiple',
  DISPLAY: 'Display only',
  UNKNOWN: 'Type not decided',
};

/**
 * Every variable name the mapping knows, sorted, for the variable dropdowns.
 * (The backend has no "list the data file's variables" API yet.)
 */
export function knownVariables(questions: Question[]): string[] {
  return Array.from(new Set(questions.flatMap((q) => q.variables))).sort();
}

/** "Q3_1, Q3_2 Q3_3" -> ["Q3_1", "Q3_2", "Q3_3"] */
export function splitVariables(text: string): string[] {
  return text.split(/[\s,]+/).map((v) => v.trim()).filter(Boolean);
}

/**
 * The lines of validation.R for one question, and the line number they start at.
 * validation.R starts each question's part with "# ---- <question id>: ..." and the next
 * part starts with "# ---- ". Keep this header when the real validation class is pasted in.
 */
export function scriptPartOf(script: string, questionId: string): { text: string; firstLine: number } | null {
  const lines = script.split('\n');
  const start = lines.findIndex((l) => l.startsWith(`# ---- ${questionId}:`));
  if (start < 0) return null;
  let end = start + 1;
  while (end < lines.length && !lines[end].startsWith('# ---- ')) end++;
  while (end > start + 1 && lines[end - 1].trim() === '') end--;      // drop blank lines at the end
  return { text: lines.slice(start, end).join('\n'), firstLine: start + 1 };
}
