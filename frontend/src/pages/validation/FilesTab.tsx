// Data validation · Files (backend step 1, APIs 5-8).
// Upload the questionnaire (.docx) and the data file (.sav); rules and other files are optional.
// When both required files are there, the backend checks the questions by itself (step 2).
// "Go to mapping" marks step 1 done (API 27).

import { api } from '../../api/client';
import type { UploadedFile } from '../../api/types';
import { FileLine, type ShownFile } from '../../components/FileLine';
import { GoButton } from '../../components/GoButton';
import { Notice } from '../../components/Notice';
import { goTo } from '../../hooks/route';
import type { TabPageProps } from '../SectionPage';

function shown(files: (UploadedFile | null)[]): ShownFile[] {
  return files.filter((f): f is UploadedFile => f !== null).map((f) => ({ name: f.original_name, size_bytes: f.size_bytes, summary: f.summary, warnings: f.warnings }));
}

export function FilesTab({ job, refresh }: TabPageProps) {
  const ready = Boolean(job.questionnaire && job.data);

  // Upload, then reload the job so the tabs and file list update.
  const after = (p: Promise<unknown>) => p.then(refresh);

  return (
    <>
      {job.steps.upload === 'done' && (
        <div style={{ marginBottom: 14 }}>
          <Notice tone="warn">
            Uploading the questionnaire or the data file again checks the questions again: your changes on Mapping and
            Logic &amp; R are lost, and the scripts must be generated again.
          </Notice>
        </div>
      )}

      <div className="card blk" style={{ marginTop: 0 }}>
        <div className="blk-h"><h2>Upload files</h2></div>
        <FileLine
          label="Questionnaire"
          extensions={['.docx']}
          files={shown([job.questionnaire])}
          onUpload={(f, p) => after(api.uploadQuestionnaire(job.id, f[0], p))}
        />
        <FileLine
          label="Data file"
          extensions={['.sav']}
          files={shown([job.data])}
          onUpload={(f, p) => after(api.uploadData(job.id, f[0], p))}
        />
        <FileLine
          label="Validation rules"
          extensions={['.xlsx']}
          hint="optional"
          files={shown([job.rules])}
          onUpload={(f, p) => after(api.uploadRules(job.id, f[0], p))}
        />
        <FileLine
          label="Other source files"
          extensions={['.sav', '.csv']}
          hint="optional, several allowed"
          multiple
          files={shown(job.other_files)}
          onUpload={(f, p) => after(api.uploadOther(job.id, f, p))}
        />
      </div>
      <p className="meta" style={{ marginTop: 10 }}>
        Up to 1 GB per file. The AI reads the questionnaire and the .sav metadata, never respondent data.
      </p>

      {ready && (
        <GoButton
          label="Go to mapping"
          onDone={async () => {
            if (job.steps.upload !== 'done') await api.completeStep(job.id, 'upload');     // API 27
            await refresh();
          }}
          onNext={() => goTo(job.id, 'validation', 'mapping')}
        />
      )}
    </>
  );
}
