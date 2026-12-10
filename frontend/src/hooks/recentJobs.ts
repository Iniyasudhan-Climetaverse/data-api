// The backend has no "list jobs" API, so the start page remembers recent jobs in this browser.
// Only id, study name and date are stored. Never file contents.

export interface RecentJob {
  id: string;
  study_name: string;
  created_at: string;
}

const KEY = 'norc-dvc-recent-jobs';
const MAX_JOBS = 20;

export function loadRecentJobs(): RecentJob[] {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? '[]');
  } catch {
    return [];
  }
}

function save(jobs: RecentJob[]): void {
  localStorage.setItem(KEY, JSON.stringify(jobs.slice(0, MAX_JOBS)));
}

export function addRecentJob(job: RecentJob): void {
  save([{ id: job.id, study_name: job.study_name, created_at: job.created_at },
    ...loadRecentJobs().filter((j) => j.id !== job.id)]);
}

export function removeRecentJob(id: string): void {
  save(loadRecentJobs().filter((j) => j.id !== id));
}
