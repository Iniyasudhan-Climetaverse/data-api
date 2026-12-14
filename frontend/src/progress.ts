// The tabs of both sections, and when each tab is "done" (gets its ✓) or open.
//
// A tab is done only after the user clicked its "Go to ..." button.
//   Data validation: read from the backend's step status (API 3), which API 27 sets to "done".
//   Data cleaning:   Files, Cleaning actions, Merge and Outputs have no backend step yet,
//                    so their ✓ is kept in this browser (localStorage). Script = backend step 6.

import type { Job, StepName } from './api/types';
import type { Section } from './hooks/route';

export interface TabInfo {
  key: string;
  label: string;
}

export const VALIDATION_TABS: TabInfo[] = [
  { key: 'files', label: 'Files' },
  { key: 'mapping', label: 'Mapping' },
  { key: 'logic', label: 'Logic & R' },
  { key: 'script', label: 'Script' },
];

export const CLEANING_TABS: TabInfo[] = [
  { key: 'files', label: 'Files' },
  { key: 'actions', label: 'Cleaning actions' },
  { key: 'merge', label: 'Merge' },
  { key: 'outputs', label: 'Outputs' },
  { key: 'script', label: 'Script' },
];

export function tabsOf(section: Section): TabInfo[] {
  return section === 'validation' ? VALIDATION_TABS : CLEANING_TABS;
}

// Which backend steps must be "done" for a validation tab to be done.
const VALIDATION_STEPS: Record<string, StepName[]> = {
  files: ['upload'],
  mapping: ['mapping'],
  logic: ['json'],
  script: ['validation', 'ambiguity'],
};

// ---------------------------------------------------------------- cleaning ✓ kept in the browser
const KEY = 'norc-dvc-cleaning-done';

function loadCleaningDone(): Record<string, string[]> {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? '{}');
  } catch {
    return {};
  }
}

/** Remember that the user clicked "Go to ..." on a cleaning tab (files, actions, merge, outputs). */
export function markCleaningTabDone(jobId: string, tab: string): void {
  const all = loadCleaningDone();
  all[jobId] = Array.from(new Set([...(all[jobId] ?? []), tab]));
  localStorage.setItem(KEY, JSON.stringify(all));
}

// ---------------------------------------------------------------- done / open
export function isTabDone(job: Job, section: Section, tab: string): boolean {
  if (section === 'validation') {
    return (VALIDATION_STEPS[tab] ?? []).every((step) => job.steps[step] === 'done');
  }
  if (tab === 'script') return job.steps.cleaning === 'done';
  return (loadCleaningDone()[job.id] ?? []).includes(tab);
}

/** Data cleaning opens once Data validation is finished (its Script tab is done). */
export function isSectionOpen(job: Job, section: Section): boolean {
  return section === 'validation' || isTabDone(job, 'validation', 'script');
}

/** A tab opens once the tab before it is done. The first tab is always open (if its section is). */
export function isTabOpen(job: Job, section: Section, tab: string): boolean {
  if (!isSectionOpen(job, section)) return false;
  const tabs = tabsOf(section);
  const index = tabs.findIndex((t) => t.key === tab);
  if (index <= 0) return index === 0;
  return isTabDone(job, section, tabs[index - 1].key);
}
