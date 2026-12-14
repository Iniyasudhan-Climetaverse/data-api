// Data cleaning · Outputs: file name, variable order and formats.
// Coming soon: today the cleaning step always writes cleaning.R, the cleaning report (.xlsx)
// and the cleaned data (.sav). The form shows the choices that will come.

import { ComingSoon } from '../../components/ComingSoon';
import { GoButton } from '../../components/GoButton';
import { goTo } from '../../hooks/route';
import { markCleaningTabDone } from '../../progress';
import type { TabPageProps } from '../SectionPage';

const FORMATS = [
  { label: 'SPSS .sav', on: true },
  { label: 'R .rds', on: false },
  { label: 'CSV .csv', on: false },
  { label: 'Excel .xlsx', on: false },
  { label: 'Stata .dta', on: false },
  { label: 'SAS transport .xpt', on: false },
  { label: 'Frequencies _frequencies.xlsx', on: false },
  { label: 'Codebook _codebook.xlsx', on: false },
];

export function OutputsTab({ job }: TabPageProps) {
  return (
    <>
      <div className="card blk" style={{ marginTop: 0 }}>
        <div className="blk-h"><h2>Outputs</h2><ComingSoon note="Choosing the outputs is not built yet." /></div>
        <div className="outputs-body">
          <div className="form-grid">
            <div className="field">
              <label htmlFor="out-name">File name</label>
              <input id="out-name" disabled value={`${job.study_name}_cleaned`} readOnly />
              <p className="hint">Today: {job.study_name}_cleaned.sav</p>
            </div>
            <div className="field">
              <label htmlFor="out-order">Variable order</label>
              <select id="out-order" disabled><option>Data file order</option></select>
            </div>
            <div className="field">
              <label htmlFor="out-values">CSV and Excel values</label>
              <select id="out-values" disabled><option>Codes</option></select>
            </div>
          </div>
          <div>
            <p className="sub-h">Formats</p>
            <div className="filters">
              {FORMATS.map((f) => (
                <button type="button" key={f.label} className="chip-btn" aria-pressed={f.on} disabled>{f.label}</button>
              ))}
            </div>
          </div>
          <p className="meta">
            Writes {job.study_name}_cleaning.R, {job.study_name}_cleaning_report.xlsx and {job.study_name}_cleaned.sav.
          </p>
        </div>
      </div>

      <GoButton
        label="Go to script"
        onDone={() => markCleaningTabDone(job.id, 'outputs')}
        onNext={() => goTo(job.id, 'cleaning', 'script')}
      />
    </>
  );
}
