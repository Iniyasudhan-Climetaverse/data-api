// The row of tabs under the page title (Files · Mapping · Logic & R · Script).
//   ✓            the tab is done (its "Go to ..." button was clicked)
//   count badge  e.g. "4/4" or "4 to check" (given by the page)
//   faded        locked: the tab before it is not done yet

import type { Job } from '../api/types';
import { linkTo, type Section } from '../hooks/route';
import { isTabDone, isTabOpen, tabsOf } from '../progress';

export interface TabBadge {
  text: string;
  tone?: 'warn' | 'good';
}

interface Props {
  job: Job;
  section: Section;
  current: string;
  badges?: Record<string, TabBadge | undefined>;   // extra badge per tab key
}

export function Tabs({ job, section, current, badges = {} }: Props) {
  return (
    <nav className="tabs" role="tablist" aria-label={section === 'validation' ? 'Data validation' : 'Data cleaning'}>
      {tabsOf(section).map((t) => {
        const open = isTabOpen(job, section, t.key);
        const done = isTabDone(job, section, t.key);
        const badge = badges[t.key];
        return (
          <a
            key={t.key}
            role="tab"
            className={`tab${open ? '' : ' disabled'}`}
            aria-selected={current === t.key}
            aria-disabled={!open}
            href={open ? linkTo(job.id, section, t.key) : undefined}
            title={open ? undefined : 'Finish the tab before it first'}
          >
            {t.label}
            {done ? (
              <span className="cnt good" aria-label="done">✓</span>
            ) : (
              badge && <span className={`cnt${badge.tone ? ` ${badge.tone}` : ''}`}>{badge.text}</span>
            )}
          </a>
        );
      })}
    </nav>
  );
}
