// The backend has no "list jobs" API, so Home remembers recent jobs in this browser.
// Only id, study name, dates and the user's name are stored. Never file contents.

import { getCurrentUser } from './currentUser';

export interface RecentJob {
  id: string;
  study_name: string;
  created_at: string;
  created_by?: string;        // who started the study
  last_opened_at?: string;    // when it was last opened in this browser
  accessed_by?: string;       // who opened it last
}

const KEY = 'norc-dvc-recent-jobs';
const MAX_JOBS = 20;

function byLastOpened(a: RecentJob, b: RecentJob): number {
  return Date.parse(b.last_opened_at ?? b.created_at) - Date.parse(a.last_opened_at ?? a.created_at);
}

/** All remembered studies, the most recently opened first. */
export function loadRecentJobs(): RecentJob[] {
  try {
    const list: RecentJob[] = JSON.parse(localStorage.getItem(KEY) ?? '[]');
    return list.sort(byLastOpened);
  } catch {
    return [];
  }
}

function save(jobs: RecentJob[]): void {
  localStorage.setItem(KEY, JSON.stringify(jobs.sort(byLastOpened).slice(0, MAX_JOBS)));
}

/** Call when a study is created or opened: remembers it, when, and by whom. */
export function addRecentJob(job: { id: string; study_name: string; created_at: string }): void {
  const user = getCurrentUser();
  const before = loadRecentJobs().find((j) => j.id === job.id);
  save([
    {
      id: job.id,
      study_name: job.study_name,
      created_at: job.created_at,
      created_by: before?.created_by ?? user,
      last_opened_at: new Date().toISOString(),
      accessed_by: user,
    },
    ...loadRecentJobs().filter((j) => j.id !== job.id),
  ]);
}

export function removeRecentJob(id: string): void {
  save(loadRecentJobs().filter((j) => j.id !== id));
}
