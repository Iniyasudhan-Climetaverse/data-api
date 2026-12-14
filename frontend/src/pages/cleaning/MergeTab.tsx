// Data cleaning · Merge (optional). Files joined to the cleaned data on RESPID.
// The whole tab is coming soon: no backend for merging yet.

import { ComingSoon } from '../../components/ComingSoon';
import { GoButton } from '../../components/GoButton';
import { Icon } from '../../components/Icon';
import { goTo } from '../../hooks/route';
import { markCleaningTabDone } from '../../progress';
import type { TabPageProps } from '../SectionPage';

const KINDS = [
  { title: 'Source data', text: 'Another .sav from the study, for example a follow-up or a second vendor file.' },
  { title: 'Weighting data', text: 'Weights for every record, including cases later removed. Weighting QC runs after the merge.' },
  { title: 'Coded data', text: 'Open ends coded by the coding team. Only respondents with text.' },
  { title: 'Other data', text: 'Paradata, sample frame or any other case-level file.' },
];

export function MergeTab({ job }: TabPageProps) {
  return (
    <>
      <div className="card blk" style={{ marginTop: 0 }}>
        <div className="blk-h">
          <h2>Files to merge <span className="count-chip">optional · joined to the cleaned data on RESPID</span></h2>
          <ComingSoon note="Merging files is not built yet." />
        </div>
        {KINDS.map((k) => (
          <div className="fline" key={k.title}>
            <strong>{k.title}</strong>
            <span className="meta" style={{ fontSize: 14 }}>{k.text}</span>
            <button type="button" className="btn btn-sm" disabled><Icon name="plus" />Add file</button>
          </div>
        ))}
      </div>

      <GoButton
        label="Go to outputs"
        onDone={() => markCleaningTabDone(job.id, 'merge')}
        onNext={() => goTo(job.id, 'cleaning', 'outputs')}
      />
    </>
  );
}
