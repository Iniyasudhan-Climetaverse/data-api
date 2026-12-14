// The white bar at the top of every page (as in the mockup):
//   logo · "Data Validation & Cleaning" · Data validation | Data cleaning · avatar menu
// The two section links only show when a study is open.

import logo from '../assets/norc-logo.png';
import type { Job } from '../api/types';
import { linkTo, type Section } from '../hooks/route';
import { isSectionOpen } from '../progress';
import { AvatarMenu } from './AvatarMenu';
import { Icon } from './Icon';

interface Props {
  job?: Job;
  section?: Section;
}

export function TopBar({ job, section }: Props) {
  return (
    <header className="topbar">
      <a className="brand" href={job ? linkTo(job.id, 'validation') : '/'} aria-label="Data Validation and Cleaning, home">
        <img className="brand-logo" src={logo} alt="NORC at the University of Chicago" width={194} height={34} />
        <span className="brand-sep" aria-hidden="true" />
        <span className="product">Data Validation &amp; Cleaning</span>
      </a>

      <nav className="mainnav" aria-label="Main">
        {job && (
          <>
            <a href={linkTo(job.id, 'validation')} aria-current={section === 'validation' ? 'page' : undefined}>
              <Icon name="validation" />Data validation
            </a>
            {isSectionOpen(job, 'cleaning') ? (
              <a href={linkTo(job.id, 'cleaning')} aria-current={section === 'cleaning' ? 'page' : undefined}>
                <Icon name="cleaning" />Data cleaning
              </a>
            ) : (
              <a aria-disabled="true" className="nav-locked" title="Finish data validation first">
                <Icon name="cleaning" />Data cleaning
              </a>
            )}
          </>
        )}
      </nav>

      <AvatarMenu job={job} />
    </header>
  );
}
