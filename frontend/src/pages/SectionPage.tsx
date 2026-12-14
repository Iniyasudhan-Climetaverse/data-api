// One section page: the page head, the tabs, and the open tab's content.
//
//   Data validation: Files · Mapping · Logic & R · Script
//   Data cleaning:   Files · Cleaning actions · Merge · Outputs · Script
//
// Each tab's content is a component in pages/validation/ or pages/cleaning/.
// TAB_PAGES says which component shows which tab.

import type { Job } from '../api/types';
import { PageHead } from '../components/PageHead';
import { Tabs, type TabBadge } from '../components/Tabs';
import type { Section } from '../hooks/route';
import { tabsOf } from '../progress';
import { CLEANING_PAGES } from './cleaning';
import { VALIDATION_PAGES } from './validation';
import { toCheck } from './validation/questions';

/** What App.tsx gives every tab page. */
export interface TabPageProps {
  job: Job;
  refresh: () => Promise<void>;       // reload the job (API 3) after an action
  item?: string;                      // e.g. the question id on Logic & R
}

const TAB_PAGES: Record<Section, Record<string, (props: TabPageProps) => JSX.Element>> = {
  validation: VALIDATION_PAGES,
  cleaning: CLEANING_PAGES,
};

/** Small counts on the tabs that come straight from the job. */
function badgesOf(job: Job, section: Section): Record<string, TabBadge | undefined> {
  if (section === 'validation') {
    const files = [job.questionnaire, job.data, job.rules].filter(Boolean).length + (job.other_files.length ? 1 : 0);
    const check = job.mapping ? toCheck(job.mapping.questions).length : 0;
    return {
      files: { text: `${files}/4` },
      mapping: check ? { text: `${check} to check`, tone: 'warn' } : undefined,
      // the ambiguity list (step 5) is on the Script tab: show how many questions are on it
      script: job.ambiguity_result && job.ambiguity_result.items.length > 0
        ? { text: `${job.ambiguity_result.items.length} to decide`, tone: 'warn' } : undefined,
    };
  }
  const carried = [job.questionnaire, job.data].filter(Boolean).length;
  const report = job.cleaning_report ? 1 : 0;
  const issues = (job.cleaning_issues ?? []).length || job.ambiguity_result?.items.length;   // ?? []: an older backend has no list
  return {
    files: { text: `${carried + report}/3` },
    actions: issues !== undefined ? { text: String(issues) } : undefined,
    outputs: { text: '3' },
  };
}

interface Props extends TabPageProps {
  section: Section;
  tab: string;
}

export function SectionPage({ job, refresh, section, tab, item }: Props) {
  const Page = TAB_PAGES[section][tab] ?? TAB_PAGES[section][tabsOf(section)[0].key];
  return (
    <main id="app" className="page">
      <div className="wide">
        <PageHead job={job} section={section} />
        <Tabs job={job} section={section} current={tab} badges={badgesOf(job, section)} />
        <Page job={job} refresh={refresh} item={item} />
      </div>
    </main>
  );
}
