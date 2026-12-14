// The top of a section page (as in the mockup):
//   STUDY NAME               (small grey caps)
//   Data validation          (big light title)
//   one line of explanation
// There is no Generate button here: generating happens only on the Script tab.

import type { Job } from '../api/types';
import type { Section } from '../hooks/route';

const TEXT: Record<Section, { title: string; meta: string }> = {
  validation: {
    title: 'Data validation',
    meta: 'Map the questionnaire to the data file, review the checks for each question, download one R script.',
  },
  cleaning: {
    title: 'Data cleaning',
    meta: 'Choose a cleaning action for each issue in the report, add files to merge, pick the outputs, then generate one R script.',
  },
};

export function PageHead({ job, section }: { job: Job; section: Section }) {
  return (
    <div className="ph">
      <div>
        <p className="eyebrow">{job.study_name}</p>
        <h1>{TEXT[section].title}</h1>
        <p className="meta">{TEXT[section].meta}</p>
      </div>
    </div>
  );
}
