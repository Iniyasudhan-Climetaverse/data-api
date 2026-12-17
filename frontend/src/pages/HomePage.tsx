// Home (/): start a new study, or open a recent one.
// Recent studies show the 2 most recently opened, with who opened them last. A search box and a date range
// look through every study remembered in this browser. There is no delete here.
// The backend has no "list jobs" API, so recent studies are remembered in this browser (hooks/recentJobs.ts).

import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { api, ApiError } from '../api/client';
import type { Job } from '../api/types';
import { HOME_RECENT_SHOWN } from '../config';
import { Icon } from '../components/Icon';
import { ErrorNotice } from '../components/Notice';
import { getCurrentUser, setCurrentUser } from '../hooks/currentUser';
import { addRecentJob, loadRecentJobs, type RecentJob } from '../hooks/recentJobs';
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

/** True when the study was opened inside the chosen days ("YYYY-MM-DD" from / to, either can be empty). */
function inDateRange(r: RecentJob, from: string, to: string): boolean {
  const t = Date.parse(r.last_opened_at ?? r.created_at);
  if (from && t < new Date(`${from}T00:00:00`).getTime()) return false;
  if (to && t > new Date(`${to}T23:59:59.999`).getTime()) return false;
  return true;
}

/** all = false: Home (2 latest studies). all = true: the All studies page (every study, with search and dates). */
export function HomePage({ all = false }: { all?: boolean }) {
  const [name, setName] = useState('');
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [recent] = useState<RecentJob[]>(loadRecentJobs);
  const [jobs, setJobs] = useState<Record<string, Job | null>>({});
  const [user, setUser] = useState(getCurrentUser);
  const [search, setSearch] = useState('');
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');

  const filtering = Boolean(search.trim() || from || to);

  // Default: the 2 most recent. With a search or a date range: every match.
  const shown = useMemo(() => {
    if (!filtering) return all ? recent : recent.slice(0, HOME_RECENT_SHOWN);
    const text = search.trim().toLowerCase();
    return recent.filter(
      (r) => (!text || r.study_name.toLowerCase().includes(text) || (r.accessed_by ?? '').toLowerCase().includes(text))
        && inDateRange(r, from, to),
    );
  }, [recent, all, filtering, search, from, to]);

  // Load the status of the studies on screen (API 3). Forget the ones the server no longer has.
  useEffect(() => {
    shown.forEach((r) => {
      if (r.id in jobs) return;
      api.getJob(r.id)
        .then((job) => setJobs((old) => ({ ...old, [r.id]: job })))
        .catch((e) => setJobs((old) => ({ ...old, [r.id]: e instanceof ApiError && e.status === 404 ? null : old[r.id] })));
    });
  }, [shown]);   // eslint-disable-line react-hooks/exhaustive-deps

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

  function clearFilters() {
    setSearch('');
    setFrom('');
    setTo('');
  }

  return (
    <main id="app" className="page">
      <div className="wide">
        <div className="ph">
          <div>
            <p className="eyebrow">Data processing</p>
            <h1>{all ? 'All studies' : 'Home'}</h1>
            {all
              ? <p className="meta"><a href="/">← Back to Home</a></p>
              : <p className="meta">Upload the questionnaire and the data file, check the questions, then download the R scripts.</p>}
          </div>
        </div>

        {!all && <form className="card blk" onSubmit={create}>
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
        </form>}

        <div style={{ marginTop: 14 }}><ErrorNotice error={error} /></div>

        <div className="card blk">
          <div className="blk-h">
            <h2>
              {all ? 'Studies' : 'Recent studies'}{' '}
              <span className="count-chip">
                {filtering ? `${shown.length} found` : all ? `${recent.length} in this browser` : `latest ${Math.min(HOME_RECENT_SHOWN, recent.length)} of ${recent.length} in this browser`}
              </span>
            </h2>
          </div>

          <div className="recent-filters">
            <div className="field">
              <label htmlFor="recent-search">Find a study</label>
              <input id="recent-search" type="search" value={search} placeholder="Study name or person" onChange={(e) => setSearch(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="recent-from">Opened from</label>
              <input id="recent-from" type="date" value={from} max={to || undefined} onChange={(e) => setFrom(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="recent-to">Opened to</label>
              <input id="recent-to" type="date" value={to} min={from || undefined} onChange={(e) => setTo(e.target.value)} />
            </div>
            <div className="field">
              <label htmlFor="recent-user">Your name</label>
              <input
                id="recent-user"
                value={user === 'Guest' ? '' : user}
                maxLength={60}
                placeholder="Guest"
                onChange={(e) => { setUser(e.target.value || 'Guest'); setCurrentUser(e.target.value); }}
              />
            </div>
            <button type="button" className="btn btn-ghost btn-sm" disabled={!filtering} onClick={clearFilters}>Clear</button>
          </div>

          {recent.length === 0 && <p className="blk-empty">No studies yet. Start one above.</p>}
          {recent.length > 0 && shown.length === 0 && <p className="blk-empty">No study matches. Change the search or the dates.</p>}
          {shown.map((r) => (
            <div className="fline study-row" key={r.id}>
              <div>
                <strong>{r.study_name}</strong>
                <p className="meta">Started {formatDate(r.created_at)}{r.created_by ? ` by ${r.created_by}` : ''}</p>
                <p className="meta">
                  Last opened {formatDate(r.last_opened_at ?? r.created_at)}{r.accessed_by ? ` by ${r.accessed_by}` : ''}
                </p>
              </div>
              <span className="meta" style={{ fontSize: 14 }}>{progressText(jobs[r.id])}</span>
              <span className="row-actions">
                <a className="btn btn-sm" href={linkTo(r.id, 'validation')}>Open<Icon name="arrow" /></a>
              </span>
            </div>
          ))}
          {!all && recent.length > HOME_RECENT_SHOWN && (
            <p className="meta" style={{ padding: '10px 20px 14px' }}>
              {filtering ? 'Search results from all studies. ' : `Showing the ${HOME_RECENT_SHOWN} most recent. `}
              <a className="btn btn-sm" href="/studies">View all studies ({recent.length})<Icon name="arrow" /></a>
            </p>
          )}
        </div>
      </div>
    </main>
  );
}
