// Data cleaning · Files.
// The questionnaire and the data file come over from Data validation.
// Optional: the validation report validation.R wrote in R (API 28). Its problems become the
// Cleaning actions; without it, the cleaning uses the default rules.
// "Go to cleaning actions" marks this tab done (kept in the browser: progress.ts).

import { api } from '../../api/client';
import type { UploadedFile } from '../../api/types';
import { FileLine } from '../../components/FileLine';
import { GoButton } from '../../components/GoButton';
import { goTo, linkTo } from '../../hooks/route';
import { markCleaningTabDone } from '../../progress';
import type { TabPageProps } from '../SectionPage';

function shown(f: UploadedFile | null) {
  return f ? [{ name: f.original_name, size_bytes: f.size_bytes, summary: f.summary, warnings: f.warnings }] : [];
}

export function CleaningFilesTab({ job, refresh }: TabPageProps) {
  const fromValidation = <a className="btn btn-ghost btn-sm" href={linkTo(job.id, 'validation', 'files')}>Replace in Data validation</a>;
  return (
    <>
      <div className="card blk" style={{ marginTop: 0 }}>
        <div className="blk-h"><h2>Upload files</h2></div>
        <FileLine
          label="Validation report"
          extensions={['.xlsx']}
          hint="optional · the …_validation_report.xlsx that validation.R wrote in R"
          files={shown(job.cleaning_report)}
          onUpload={(f, p) => api.uploadValidationReport(job.id, f[0], p).then(refresh)}
        />
        <FileLine label="Questionnaire" extensions={['.docx']} files={shown(job.questionnaire)} action={fromValidation} />
        <FileLine label="Data file" extensions={['.sav']} files={shown(job.data)} action={fromValidation} />
      </div>
      <p className="meta" style={{ marginTop: 10 }}>
        The questionnaire and the data file come over from Data validation. With the validation report you choose an action for
        each problem it found; without it, the cleaning uses the default rules.
      </p>

      <GoButton
        label="Go to cleaning actions"
        onDone={() => markCleaningTabDone(job.id, 'files')}
        onNext={() => goTo(job.id, 'cleaning', 'actions')}
      />
    </>
  );
}
