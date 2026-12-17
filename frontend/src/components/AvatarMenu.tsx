// The round button at the top right and its menu:
//   the open study · + New study · the 5 most recent studies · All recent studies
// (There is no sign-in yet, so the circle shows the study's first letters.)

import { useEffect, useRef, useState } from 'react';
import type { Job } from '../api/types';
import { HOME_RECENT_SHOWN } from '../config';
import { loadRecentJobs } from '../hooks/recentJobs';
import { linkTo, onRouteChange } from '../hooks/route';
import { formatDate } from '../utils';
import { Icon } from './Icon';

function initialsOf(name: string): string {
  const letters = name.replace(/[^A-Za-z0-9]/g, '');
  return (letters.slice(0, 2) || 'DV').toUpperCase();
}

export function AvatarMenu({ job }: { job?: Job }) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  // Close on a click outside the menu, on Escape, and when the page changes.
  useEffect(() => {
    if (!open) return;
    const onClick = (e: MouseEvent) => {
      if (box.current && !box.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    const onRoute = () => setOpen(false);
    document.addEventListener('mousedown', onClick);
    document.addEventListener('keydown', onKey);
    const stopRoute = onRouteChange(onRoute);
    return () => {
      document.removeEventListener('mousedown', onClick);
      document.removeEventListener('keydown', onKey);
      stopRoute();
    };
  }, [open]);

  const recent = loadRecentJobs().filter((j) => j.id !== job?.id).slice(0, HOME_RECENT_SHOWN);

  return (
    <div className="profile" ref={box}>
      <button
        type="button"
        className="avatar"
        aria-haspopup="true"
        aria-expanded={open}
        aria-label="Open the study menu"
        onClick={() => setOpen(!open)}
      >
        {job ? initialsOf(job.study_name) : 'DV'}
      </button>

      {open && (
        <div className="profile-menu" role="menu">
          {job ? (
            <>
              <p className="pm-name">{job.study_name}</p>
              <p className="pm-meta">Started {formatDate(job.created_at)}</p>
            </>
          ) : (
            <>
              <p className="pm-name">No study open</p>
              <p className="pm-meta">Start one, or open a recent study</p>
            </>
          )}
          <a href="/" className="pm-item" role="menuitem"><Icon name="plus" />New study</a>
          {recent.length > 0 && <p className="pm-group">Recent studies</p>}
          {recent.map((j) => (
            <a key={j.id} href={linkTo(j.id, 'validation')} className="pm-item" role="menuitem">
              <Icon name="folder" />
              <span className="pm-text">{j.study_name}<small>Started {formatDate(j.created_at)}</small></span>
            </a>
          ))}
          <a href="/studies" className="pm-item" role="menuitem"><Icon name="clock" />All studies</a>
        </div>
      )}
    </div>
  );
}
