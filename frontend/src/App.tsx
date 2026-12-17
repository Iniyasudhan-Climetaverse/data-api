// The whole app: top bar + one page, chosen from the address bar (hooks/route.ts).
//
//   /                                    HomePage (new study, the 2 latest studies)
//   /studies                             HomePage with all=true (every study, search and dates)
//   /job/<id>/validation|cleaning/<tab>  SectionPage for that study
//
// A locked tab (the tab before it is not done) sends you to the last tab you can open.

import { useEffect } from 'react';
import type { Job } from './api/types';
import { ErrorNotice } from './components/Notice';
import { Toast } from './components/Toast';
import { TopBar } from './components/TopBar';
import { addRecentJob, removeRecentJob } from './hooks/recentJobs';
import { useJob } from './hooks/useJob';
import { goTo, useAppRoute, type Section } from './hooks/route';
import { HomePage } from './pages/HomePage';
import { SectionPage } from './pages/SectionPage';
import { isSectionOpen, isTabOpen, tabsOf } from './progress';

/** The tab to show: the one asked for if it is open, else the last open tab of the section. */
function allowedPlace(job: Job, section: Section, tab: string): { section: Section; tab: string } {
  if (!isSectionOpen(job, section)) section = 'validation';
  const tabs = tabsOf(section);
  if (tabs.some((t) => t.key === tab) && isTabOpen(job, section, tab)) return { section, tab };
  const open = tabs.filter((t) => isTabOpen(job, section, t.key));
  return { section, tab: open[open.length - 1].key };
}

function JobPage({ jobId, section, tab, item }: { jobId: string; section: Section; tab: string; item?: string }) {
  const { job, error, refresh } = useJob(jobId);

  // Remember the study for Home; forget it if the server no longer has it.
  useEffect(() => {
    if (job) addRecentJob(job);
    if (error?.status === 404) removeRecentJob(jobId);
  }, [job, error, jobId]);

  // A locked tab in the address: move to the last tab that is open.
  const place = job ? allowedPlace(job, section, tab) : null;
  useEffect(() => {
    if (place && (place.section !== section || place.tab !== tab)) goTo(jobId, place.section, place.tab);
  }, [place?.section, place?.tab, section, tab, jobId]);   // eslint-disable-line react-hooks/exhaustive-deps

  if (!job) {
    return (
      <>
        <TopBar />
        <main id="app" className="page">
          <div className="wide">
            {error ? (
              <>
                <ErrorNotice error={error} />
                <p style={{ marginTop: 14 }}><a className="btn" href="/">Back to Home</a></p>
              </>
            ) : (
              <p className="meta"><span className="spin" aria-hidden="true" /> Loading the study…</p>
            )}
          </div>
        </main>
      </>
    );
  }

  return (
    <>
      <TopBar job={job} section={place!.section} />
      <SectionPage job={job} refresh={refresh} section={place!.section} tab={place!.tab} item={item} />
    </>
  );
}

export default function App() {
  const route = useAppRoute();
  return (
    <>
      {route.page === 'job' ? (
        <JobPage key={route.jobId} jobId={route.jobId} section={route.section} tab={route.tab} item={route.item} />
      ) : (
        <>
          <TopBar />
          <HomePage all={route.page === 'studies'} />
        </>
      )}
      <Toast />
    </>
  );
}
