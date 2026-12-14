// Start page (#/): start a new study, or open / delete a recent one.
// The backend has no "list jobs" API, so recent studies are remembered in this browser (hooks/recentJobs.ts).

import { useEffect, useState, type FormEvent } from 'react';
import { api, ApiError } from '../api/client';
import type { Job } from '../api/types';
import { Icon } from '../components/Icon';
import { ErrorNotice } from '../components/Notice';
import { showToast } from '../components/Toast';
import { addRecentJob, loadRecentJobs, removeRecentJob, type RecentJob } from '../hooks/recentJobs';
import { goTo, linkTo } from '../hooks/route';
import { isTabDone, VALIDATION_TABS } from '../progress';
import { formatDate } from '../utils';

/** "Validation 2 of 4" / "Cleaning ready" ... for one study row. */
function progressText(job: Job | null | undefined): string {
  if (job === undefined) return 'Loading…';
  if (job === null) return 'Not found on the server';
  if (job.steps.cleaning === 'done') return 'Finished';
  if (isTabDone(job, 'validation', 'script')) return 'Data cleaning';
  const done = VALIDATION_TABS.filter((t) => isTabDone(job, 'validation', t.key)).length;
  return `Data validation · ${done} of ${VALIDATION_TABS.length} tabs done`;
}

export function HomePage() {
  const [name, setName] = useState('');
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [recent, setRecent] = useState<RecentJob[]>(loadRecentJobs);
  const [jobs, setJobs] = useState<Record<string, Job | null>>({});
  const [confirmId, setConfirmId] = useState<string | null>(null);

  // Load each recent study's status (API 3). Forget the ones the server no longer has.
  useEffect(() => {
    recent.forEach((r) => {
      api.getJob(r.id)
        .then((job) => setJobs((old) => ({ ...old, [r.id]: job })))
        .catch((e) => setJobs((old) => ({ ...old, [r.id]: e instanceof ApiError && e.status === 404 ? null : old[r.id] })));
    });
  }, [recent]);

  async function create(e: FormEvent) {
    e.preventDefault();
    setCreating(true);
    setError(null);
    try {
      const job = await api.createJob(name.trim() || 'STUDY');            // API 2
      addRecentJob(job);
      goTo(job.id, 'validation', 'files');
    } catch (err) {
      setError(err);
    } finally {
      setCreating(false);
    }
  }

  async function remove(id: string) {
    try {
      await api.deleteJob(id);                                           // API 4
    } catch (err) {
      if (!(err instanceof ApiError && err.status === 404)) {
        setError(err);
        return;
      }
    }
    removeRecentJob(id);
    setRecent(loadRecentJobs());
    setConfirmId(null);
    showToast('Study deleted');
  }

  return (
    <main id="app" className="page">
      <div className="wide">
        <div className="ph">
          <div>
            <p className="eyebrow">Data processing</p>
            <h1>Start a study</h1>
            <p className="meta">Upload the questionnaire and the data file, check the questions, then download the R scripts.</p>
          </div>
        </div>

        <form className="card blk" onSubmit={create}>
          <div className="blk-h"><h2>New study</h2></div>
          <div className="new-study">
            <div className="field">
              <label htmlFor="study-name">Study name</label>
              <input id="study-name" value={name} maxLength={80} placeholder="Enter the study name" onChange={(e) => setName(e.target.value)} />
              <p className="hint">Used to name the scripts and files you download.</p>
            </div>
            <button type="submit" className="btn btn-primary" disabled={creating}>
              {creating && <span className="spin" aria-hidden="true" />}
              Start study<Icon name="arrow" />
            </button>
          </div>
        </form>

        <div style={{ marginTop: 14 }}><ErrorNotice error={error} /></div>

        <div className="card blk">
          <div className="blk-h">
            <h2>Recent studies <span className="count-chip">{recent.length} in this browser</span></h2>
          </div>
          {recent.length === 0 && <p className="blk-empty">No studies yet. Start one above.</p>}
          {recent.map((r) => (
            <div className="fline study-row" key={r.id}>
              <div>
                <strong>{r.study_name}</strong>
                <p className="meta">Started {formatDate(r.created_at)}</p>
              </div>
              <span className="meta" style={{ fontSize: 14 }}>{progressText(jobs[r.id])}</span>
              {confirmId === r.id ? (
                <span className="row-actions">
                  <span className="bad" style={{ fontSize: 13, fontWeight: 600 }}>Delete the study and all its files?</span>
                  <button type="button" className="btn btn-sm" onClick={() => setConfirmId(null)}>Cancel</button>
                  <button type="button" className="btn btn-sm btn-danger" onClick={() => remove(r.id)}>Delete</button>
                </span>
              ) : (
                <span className="row-actions">
                  <button type="button" className="btn btn-ghost btn-sm" onClick={() => setConfirmId(r.id)}>
                    <Icon name="trash" />Delete
                  </button>
                  <a className="btn btn-sm" href={linkTo(r.id, 'validation')}>Open<Icon name="arrow" /></a>
                </span>
              )}
            </div>
          ))}
        </div>
      </div>
    </main>
  );
}
