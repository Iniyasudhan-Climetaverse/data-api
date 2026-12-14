// Data validation · Script (backend steps 4 and 5).
//   numbers · Instructions for the AI (API 15) · Generate validation script (API 16)
//   then: questions still to check (API 19/20) · validation.R (APIs 17/18) · JSON files (API 14)
// This is the ONLY place where validation.R is generated.
// "Go to data cleaning" marks steps 4 and 5 done (API 27).

import { useEffect, useState } from 'react';
import { api } from '../../api/client';
import { hasResults, type AmbiguityResult } from '../../api/types';
import { CodeView } from '../../components/CodeView';
import { GoButton } from '../../components/GoButton';
import { Icon } from '../../components/Icon';
import { InstructionsCard } from '../../components/InstructionsCard';
import { KpiRow } from '../../components/Kpi';
import { ErrorNotice, Notice } from '../../components/Notice';
import { SampleTag } from '../../components/SampleTag';
import { showToast } from '../../components/Toast';
import { goTo, linkTo } from '../../hooks/route';
import { formatBytes } from '../../utils';
import type { TabPageProps } from '../SectionPage';
import { toCheck } from './questions';

export function ScriptTab({ job, refresh }: TabPageProps) {
  const questions = job.mapping?.questions ?? [];
  const status = job.steps.validation;
  const made = hasResults(status);                  // validation.R exists and is up to date
  const result = job.validation_result;

  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [script, setScript] = useState<string | null>(null);
  const [list, setList] = useState<AmbiguityResult | null>(null);

  // Load validation.R (API 17) and the list of questions still to check (API 19) once they exist.
  useEffect(() => {
    setScript(null);
    setList(null);
    if (!made) return;
    api.getValidationScript(job.id).then(setScript).catch(setError);
    api.getAmbiguities(job.id).then(setList).catch(setError);
  }, [job.id, made, result]);

  async function generate() {
    setGenerating(true);
    setError(null);
    try {
      await api.generateValidation(job.id);                              // API 16 (also makes the list, step 5)
      await refresh();
      showToast('validation.R generated');
    } catch (e) {
      setError(e);
    } finally {
      setGenerating(false);
    }
  }

  const stillToCheck = list ? list.items.length : toCheck(questions).length;
  const generateButton = (small: boolean) => (
    <button type="button" className={small ? 'btn btn-sm' : 'btn btn-primary'} disabled={generating} onClick={generate}>
      {generating ? <span className="spin" aria-hidden="true" /> : <Icon name="play" />}
      {small ? 'Generate again' : 'Generate validation script'}
    </button>
  );
  const download = (f: () => Promise<void>) => () => f().catch((e) => showToast(e instanceof Error ? e.message : String(e)));

  return (
    <>
      <KpiRow items={[
        { label: 'Questions', value: questions.length, sub: `${job.json_result?.variable_count ?? '—'} data variables` },
        { label: 'Checks', value: result && made ? result.sections : '—', sub: 'sections in validation.R' },
        { label: 'Your corrections', value: questions.filter((q) => q.edited).length },
        { label: 'Still to check', value: stillToCheck, tone: stillToCheck ? 'warn' : 'good' },
      ]} />

      <InstructionsCard
        label="Anything the validation script should know"
        placeholder="Write any rules the validation script should follow, in plain words."
        savedText={job.validation_instructions}
        scriptExists={made}
        onSave={async (text) => {
          await api.saveValidationInstructions(job.id, text);              // API 15
          await refresh();
        }}
      />

      <div style={{ marginTop: 14 }}><ErrorNotice error={error} /></div>

      {/* Problems found while making the JSON files (step 3): questions the script cannot check. */}
      {job.json_result && job.json_result.warnings.length > 0 && (
        <div style={{ marginBottom: 14 }}>
          <Notice tone="warn">
            {job.json_result.warnings.length} thing{job.json_result.warnings.length === 1 ? '' : 's'} to fix on Logic &amp; R first, or these
            questions are not fully checked: {job.json_result.warnings.slice(0, 6).join(' · ')}
            {job.json_result.warnings.length > 6 ? ` · and ${job.json_result.warnings.length - 6} more` : ''}
          </Notice>
        </div>
      )}

      {!made ? (
        <>
          {status === 'stale' && (
            <Notice tone="warn">validation.R is out of date because the questions or the instructions changed. Generate it again.</Notice>
          )}
          <div className="card blk">
            <div className="blk-foot">
              <span className="meta" style={{ fontSize: 14 }}>
                Builds one validation.R from the checked questions and your instructions, and the list of questions still to check.
              </span>
              {generateButton(false)}
            </div>
          </div>
        </>
      ) : (
        <>
          {list && list.items.length > 0 && (
            <Notice tone="warn">
              {list.items.length} question{list.items.length === 1 ? '' : 's'} still to check:{' '}
              {list.items.map((it, i) => (
                <span key={it.question_id + it.issue}>
                  {i > 0 && ', '}
                  <a href={linkTo(job.id, 'validation', 'logic', it.question_id)}>{it.question_id}</a>
                </span>
              ))}
              . You can still download.{' '}
              <a href="#" onClick={(e) => { e.preventDefault(); download(() => api.downloadAmbiguities(job.id))(); }}>
                Download the list ({list.report.name})
              </a>
            </Notice>
          )}

          <CodeView
            text={script}
            fileName="validation.R"
            onDownload={() => api.downloadValidationScript(job.id)}
            extra={<>{generateButton(true)}<SampleTag placeholder={result?.placeholder} /></>}
          />

          {result?.warnings.map((w) => <p key={w} className="meta" style={{ marginTop: 8 }}>{w}</p>)}

          {job.json_result && (
            <div className="card blk">
              <div className="fline">
                <strong>JSON files</strong>
                <span className="meta" style={{ fontSize: 14 }}>
                  Made from the checked questions: question text, variable names and labels only.{' '}
                  {job.json_result.files.map((f) => `${f.name} (${formatBytes(f.size_bytes)})`).join(' · ')}
                </span>
                <span className="row-actions">
                  <button type="button" className="btn btn-sm" onClick={download(() => api.downloadJson(job.id, 'questionnaire'))}>
                    <Icon name="download" />questionnaire.json
                  </button>
                  <button type="button" className="btn btn-sm" onClick={download(() => api.downloadJson(job.id, 'sav_metadata'))}>
                    <Icon name="download" />sav_metadata.json
                  </button>
                </span>
              </div>
            </div>
          )}
        </>
      )}

      <GoButton
        label="Go to data cleaning"
        disabled={!made}
        onDone={async () => {
          if (job.steps.validation !== 'done') await api.completeStep(job.id, 'validation');   // API 27
          if (job.steps.ambiguity !== 'done') await api.completeStep(job.id, 'ambiguity');     // API 27
          await refresh();
        }}
        onNext={() => goTo(job.id, 'cleaning', 'files')}
      />
    </>
  );
}
