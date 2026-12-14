// Data cleaning · Script (backend step 6).
//   numbers · Instructions for the AI (API 21) · Generate cleaning script (API 22)
//   then: cleaning.R (APIs 23/24) · cleaning report (API 25) · cleaned data (API 26)
// This is the ONLY place where cleaning.R is generated.
// "Finish job" marks step 6 done (API 27).

import { useEffect, useState } from 'react';
import { api } from '../../api/client';
import { hasResults } from '../../api/types';
import { CodeView } from '../../components/CodeView';
import { GoButton } from '../../components/GoButton';
import { Icon } from '../../components/Icon';
import { InstructionsCard } from '../../components/InstructionsCard';
import { KpiRow } from '../../components/Kpi';
import { ErrorNotice, Notice } from '../../components/Notice';
import { SampleTag } from '../../components/SampleTag';
import { showToast } from '../../components/Toast';
import { goHome } from '../../hooks/route';
import { formatBytes } from '../../utils';
import type { TabPageProps } from '../SectionPage';

export function CleaningScriptTab({ job, refresh }: TabPageProps) {
  const status = job.steps.cleaning;
  const made = hasResults(status);
  const result = job.cleaning_result;

  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [script, setScript] = useState<string | null>(null);

  useEffect(() => {
    setScript(null);
    if (made) api.getCleaningScript(job.id).then(setScript).catch(setError);       // API 23
  }, [job.id, made, result]);

  async function generate() {
    setGenerating(true);
    setError(null);
    try {
      await api.generateCleaning(job.id);                                          // API 22
      await refresh();
      showToast('cleaning.R generated');
    } catch (e) {
      setError(e);
    } finally {
      setGenerating(false);
    }
  }

  const generateButton = (small: boolean) => (
    <button type="button" className={small ? 'btn btn-sm' : 'btn btn-primary'} disabled={generating} onClick={generate}>
      {generating ? <span className="spin" aria-hidden="true" /> : <Icon name="play" />}
      {small ? 'Generate again' : 'Generate cleaning script'}
    </button>
  );
  const download = (f: () => Promise<void>) => () => f().catch((e) => showToast(e instanceof Error ? e.message : String(e)));

  const issues = job.ambiguity_result?.items.length ?? 0;
  return (
    <>
      <KpiRow items={[
        { label: 'Cleaning actions', value: made && result ? result.changes.length : '—', sub: `${issues} open questions from validation` },
        { label: 'Your own R', value: 0, sub: 'coming soon' },
        { label: 'Merges', value: 0, sub: 'coming soon' },
        { label: 'Status', value: status === 'done' ? 'Finished' : made ? 'Ready' : status === 'stale' ? 'Out of date' : 'Not generated yet', small: true },
      ]} />

      <InstructionsCard
        label="Anything the cleaning script should do"
        placeholder="Write any rules the cleaning script should follow, in plain words."
        savedText={job.cleaning_instructions}
        scriptExists={made}
        onSave={async (text) => {
          await api.saveCleaningInstructions(job.id, text);                         // API 21
          await refresh();
        }}
      />

      <div style={{ marginTop: 14 }}><ErrorNotice error={error} /></div>

      {!made ? (
        <>
          {status === 'stale' && <Notice tone="warn">cleaning.R is out of date because something before it changed. Generate it again.</Notice>}
          <div className="card blk">
            <div className="blk-foot">
              <span className="meta" style={{ fontSize: 14 }}>
                Builds one cleaning.R with your instructions, plus the cleaning report and the cleaned data.
              </span>
              {generateButton(false)}
            </div>
          </div>
        </>
      ) : (
        <>
          <CodeView
            text={script}
            fileName="cleaning.R"
            onDownload={() => api.downloadCleaningScript(job.id)}
            extra={<>{generateButton(true)}<SampleTag placeholder={result?.placeholder} /></>}
          />
          {result?.warnings.map((w) => <p key={w} className="meta" style={{ marginTop: 8 }}>{w}</p>)}

          {result && (
            <div className="card blk">
              <div className="fline">
                <strong>Cleaning report</strong>
                <span className="meta" style={{ fontSize: 14 }}>Every change: question, variable, action, cases · {formatBytes(result.report.size_bytes)}</span>
                <button type="button" className="btn btn-sm" onClick={download(() => api.downloadCleaningReport(job.id))}><Icon name="download" />Download</button>
              </div>
              <div className="fline">
                <strong>Cleaned data</strong>
                <span className="meta" style={{ fontSize: 14 }}>{job.study_name}_cleaned.sav · {formatBytes(result.cleaned_data.size_bytes)}</span>
                <button type="button" className="btn btn-sm" onClick={download(() => api.downloadCleanedData(job.id))}><Icon name="download" />Download</button>
              </div>
            </div>
          )}
        </>
      )}

      <GoButton
        label="Finish job"
        icon="check"
        disabled={!made}
        onDone={async () => {
          if (job.steps.cleaning !== 'done') await api.completeStep(job.id, 'cleaning');   // API 27
          await refresh();
          showToast(`${job.study_name}: all steps are done`);
        }}
        onNext={goHome}
      />
    </>
  );
}
