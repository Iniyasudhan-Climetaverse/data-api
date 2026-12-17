// Data validation · Logic & R (backend step 3).
// Left: every question with a status dot. Right: one question:
//   its type, data variables and base (who is asked) - editable (API 11),
//   the checks the person added ("Add a check", API 31 / 32),
//   its lines of validation.R (after the script was generated on the Script tab).
// "Go to script" creates the JSON files (API 12) and marks step 3 done (API 27).

import { useEffect, useState } from 'react';
import { api } from '../../api/client';
import { hasResults, QUESTION_TYPES, type Question, type QuestionType } from '../../api/types';
import { CodeView } from '../../components/CodeView';
import { CheckPanel } from '../../components/CheckPanel';
import { GoButton } from '../../components/GoButton';
import { Icon } from '../../components/Icon';
import { Notice } from '../../components/Notice';
import { showToast } from '../../components/Toast';
import { goTo, linkTo } from '../../hooks/route';
import type { TabPageProps } from '../SectionPage';
import { StatusText } from './MappingTab';
import { useListFilter } from './useListFilter';
import { knownVariables, logicStatusOf, routingWarnings, scriptPartOf, splitVariables, TYPE_NAME } from './questions';

/** Short pills under the question: answers, range, special codes. "1–4 Excellent … Poor", "77, 98, 99 special" */
function answerPills(q: Question): string[] {
  const pills: string[] = [];
  const opts = q.options ?? [];
  if (opts.length > 0 && opts.length <= 6) pills.push(...opts.map((o) => `${o.code} ${o.label}`));
  else if (opts.length > 6) pills.push(`${opts[0].code}–${opts[opts.length - 1].code} · ${opts.length} answers`);
  if (q.valid_range) pills.push(`Range ${q.valid_range[0]}–${q.valid_range[1]}`);
  if (q.max_choices) pills.push(`Up to ${q.max_choices} answers`);
  if (q.special_codes?.length) pills.push(`${q.special_codes.join(', ')} special codes`);
  if (q.variables.length > 1) pills.push(`${q.variables.length} variables`);
  return pills;
}

const DOT: Record<string, string> = { mapped: '', corrected: '', check: ' review', nodata: ' nodata' };

/** The editable fields of one question. Saves only what changed. */
function QuestionForm({ jobId, q, variables, refresh }: { jobId: string; q: Question; variables: string[]; refresh: () => Promise<void> }) {
  const [type, setType] = useState<QuestionType>(q.type);
  const [vars, setVars] = useState(q.variables.join(', '));
  const [base, setBase] = useState(q.base);
  const [saving, setSaving] = useState(false);

  // Another question opened, or the job reloaded: start from the saved values.
  useEffect(() => {
    setType(q.type);
    setVars(q.variables.join(', '));
    setBase(q.base);
  }, [q]);

  const newVars = splitVariables(vars);
  const changes = {
    ...(type !== q.type ? { type } : {}),
    ...(newVars.join(',') !== q.variables.join(',') ? { variables: newVars } : {}),
    ...(base.trim() !== q.base ? { base: base.trim() } : {}),
  };
  const dirty = Object.keys(changes).length > 0;

  async function save() {
    setSaving(true);
    try {
      await api.updateQuestion(jobId, q.id, changes);                    // API 11
      await refresh();
      showToast(`${q.id} saved. The JSON and validation.R will be made again.`);
    } catch (e) {
      showToast(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <div className="lrow">
        <strong>Type</strong>
        <select className="ed" value={type} onChange={(e) => setType(e.target.value as QuestionType)} aria-label="Question type">
          {QUESTION_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
        </select>
        <span className="meta">How the question is answered</span>
        <span />
      </div>
      <div className="lrow">
        <strong>Variable{newVars.length === 1 ? '' : 's'}</strong>
        <input className="ed" value={vars} list="known-variables" onChange={(e) => setVars(e.target.value)} aria-label="Data variables" placeholder="Not in data" />
        <span className="meta">Pick the right variable if the match is wrong. Several: separate with commas</span>
        <span />
      </div>
      <div className="lrow">
        <strong>Base (asked if)</strong>
        <input className="ed" value={base} onChange={(e) => setBase(e.target.value)} aria-label="Base" />
        <span className="meta">ALL = everyone, or an R condition on other variables</span>
        <span />
      </div>
      <datalist id="known-variables">{variables.map((v) => <option key={v} value={v} />)}</datalist>
      {dirty && (
        <div className="instr-actions">
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => { setType(q.type); setVars(q.variables.join(', ')); setBase(q.base); }}>Undo</button>
          <button type="button" className="btn btn-primary btn-sm" disabled={saving} onClick={save}>
            {saving && <span className="spin" aria-hidden="true" />}Save changes
          </button>
        </div>
      )}
    </>
  );
}

export function LogicTab({ job, refresh, item }: TabPageProps) {
  const questions = job.mapping?.questions ?? [];
  const q = questions.find((x) => x.id === item) ?? questions[0];
  const index = q ? questions.indexOf(q) : -1;

  // The list on the left: All, To check (routing needs a look) or Corrected. ?show=corrected opens on that list.
  const [filter, setFilter] = useListFilter(job.id, 'logic');
  const toCheckList = questions.filter((x) => logicStatusOf(x) === 'check');
  const correctedList = questions.filter((x) => x.edited);
  const listed = filter === 'check' ? toCheckList : filter === 'corrected' ? correctedList : questions;

  // validation.R, if it was generated: show this question's lines.
  const scriptStatus = job.steps.validation;
  const [script, setScript] = useState<string | null>(null);
  useEffect(() => {
    setScript(null);
    if (hasResults(scriptStatus)) api.getValidationScript(job.id).then(setScript).catch(() => setScript(null));   // API 17
  }, [job.id, scriptStatus, job.validation_result]);

  if (!q) return <Notice tone="warn">There are no questions yet. Upload the files first.</Notice>;
  const part = script ? scriptPartOf(script, q.id) : null;
  const prev = questions[index - 1];
  const next = questions[index + 1];

  return (
    <>
      <div className="logic-shell">
        <div className="card qlist">
          <div className="qlist-top">
            <div className="filters">
              <button type="button" className="chip-btn" aria-pressed={filter === 'all'} onClick={() => setFilter('all')}>All · {questions.length}</button>
              <button type="button" className="chip-btn" aria-pressed={filter === 'check'} onClick={() => setFilter('check')}>To check · {toCheckList.length}</button>
              <button type="button" className="chip-btn" aria-pressed={filter === 'corrected'} onClick={() => setFilter('corrected')}>Corrected · {correctedList.length}</button>
            </div>
          </div>
          <ul>
            {listed.length === 0 && <li className="meta" style={{ padding: 10 }}>No questions in this list.</li>}
            {listed.map((x) => (
              <li key={x.id}>
                <a href={linkTo(job.id, 'validation', 'logic', x.id)} aria-current={x.id === q.id ? 'page' : undefined}>
                  <strong>{x.id}</strong>
                  <span className="t">{x.text}</span>
                  <i className={`qdot${DOT[logicStatusOf(x)]}`} title={logicStatusOf(x)} />
                </a>
              </li>
            ))}
          </ul>
        </div>

        <div>
          <div className="card" style={{ overflow: 'hidden' }}>
            <div className="qhead" style={{ borderBottom: '1px solid var(--line)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}>
                <span className="qid">{q.id} · {TYPE_NAME[q.type]}</span>
                <span className="row-actions">
                  <StatusText q={q} on="logic" />
                  <a className="btn btn-ghost btn-sm" href={linkTo(job.id, 'validation', 'mapping', q.id)}><Icon name="back" />Mapping</a>
                </span>
              </div>
              <h2>{q.text}</h2>
              <div className="opts">
                {answerPills(q).map((text) => <span className="pill" key={text}>{text}</span>)}
                {q.base !== 'ALL' && <span className="pill blue">Asked if {q.base}</span>}
              </div>
              {!q.edited && routingWarnings(q).map((w) => <p key={w} className="meta warn-text">{w}</p>)}
            </div>

            <div className="mbody">
              <QuestionForm jobId={job.id} q={q} variables={knownVariables(questions)} refresh={refresh} />

              <CheckPanel jobId={job.id} q={q} checks={job.custom_checks ?? []} refresh={refresh} />

              <p className="sub-h" style={{ margin: '10px 0 0' }}>
                R script <span className="meta" style={{ textTransform: 'none', letterSpacing: 0, fontWeight: 400 }}>
                  · part of validation.R{part ? ` · lines ${part.firstLine}–${part.firstLine + part.text.split('\n').length - 1}` : ''}
                </span>
              </p>
              {part ? (
                <CodeView text={part.text} firstLine={part.firstLine} maxHeight={300} />
              ) : (
                <p className="meta">
                  {job.steps.validation === 'stale'
                    ? 'validation.R is out of date. Generate it again on the Script tab to see this question’s lines.'
                    : hasResults(job.steps.validation)
                      ? 'validation.R has no lines for this question.'
                      : 'This question’s R lines show here after you generate validation.R on the Script tab.'}
                </p>
              )}
            </div>
          </div>

          <div className="qnav">
            {prev ? <a className="btn" href={linkTo(job.id, 'validation', 'logic', prev.id)}><Icon name="back" />{prev.id}</a> : <span />}
            {next ? <a className="btn" href={linkTo(job.id, 'validation', 'logic', next.id)}>{next.id}<Icon name="arrow" /></a> : <span />}
          </div>
        </div>
      </div>

      <GoButton
        label="Go to script"
        onDone={async () => {
          if (!hasResults(job.steps.json)) await api.createJson(job.id);                     // API 12
          if (job.steps.json !== 'done') await api.completeStep(job.id, 'json');             // API 27
          await refresh();
        }}
        onNext={() => goTo(job.id, 'validation', 'script')}
      />
    </>
  );
}
