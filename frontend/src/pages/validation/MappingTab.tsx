// Data validation · Mapping (backend step 2, APIs 9-11).
// Every question with its data variable and a status. Pick another variable if the match is wrong.
// "Go to Logic & R" marks step 2 done (API 27).

import { useEffect, useState } from 'react';
import { api } from '../../api/client';
import type { Question, VariableInfo } from '../../api/types';
import { ConfirmDialog } from '../../components/ConfirmDialog';
import { GoButton } from '../../components/GoButton';
import { Icon } from '../../components/Icon';
import { Notice } from '../../components/Notice';
import { SampleTag } from '../../components/SampleTag';
import { VariablePicker } from '../../components/VariablePicker';
import { showToast } from '../../components/Toast';
import { goTo, linkTo } from '../../hooks/route';
import { isTabOpen } from '../../progress';
import type { TabPageProps } from '../SectionPage';
import { useListFilter } from './useListFilter';
import { knownVariables, logicStatusOf, mappingWarnings, STATUS_TEXT, statusOf, toCheck } from './questions';

export function StatusText({ q, on = 'mapping' }: { q: Question; on?: 'mapping' | 'logic' }) {
  const s = on === 'logic' ? logicStatusOf(q) : statusOf(q);
  const good = s === 'mapped' || s === 'corrected';
  return (
    <span className={`st ${good ? 'ok' : 'chk'}`}>
      <Icon name={good ? 'check' : 'warn'} />{STATUS_TEXT[s]}
    </span>
  );
}

export function MappingTab({ job, refresh, item }: TabPageProps) {
  const [filter, setFilter, showAllOnce] = useListFilter(job.id, 'mapping');
  const [saving, setSaving] = useState<string | null>(null);
  const [dataVariables, setDataVariables] = useState<VariableInfo[] | null>(null);
  const [askFor, setAskFor] = useState<string | null>(null);        // a question whose Logic & R is still locked

  // Every variable of the data file (API 30), so any of them can be picked, not only those already in use.
  useEffect(() => {
    setDataVariables(null);
    if (job.data) api.listVariables(job.id).then(setDataVariables).catch(() => setDataVariables(null));
  }, [job.id, job.data?.stored_path, job.mapping?.questions.length]);   // eslint-disable-line react-hooks/exhaustive-deps

  // Coming back from Logic & R for one question: bring that row into view. The list the person chose stays,
  // unless that row is not in it (then the whole list is shown for this visit).
  useEffect(() => {
    if (!item) return;
    const q = job.mapping?.questions.find((x) => x.id === item);
    const inList = filter === 'all' || (filter === 'corrected' && q?.edited) || (filter === 'check' && q && toCheck([q]).length > 0);
    if (!inList) showAllOnce();
    const t = window.setTimeout(() => document.getElementById(`q-${item}`)?.scrollIntoView({ block: 'center', behavior: 'smooth' }), 50);
    return () => window.clearTimeout(t);
  }, [item, job.mapping?.questions.length]);

  const mapping = job.mapping;
  if (!mapping) return <Notice tone="warn">The questions are not checked yet. Upload the questionnaire and the data file first.</Notice>;

  const questions = mapping.questions;
  // Fall back to the names already used when the list cannot be loaded.
  const variables: VariableInfo[] = dataVariables ?? knownVariables(questions).map((name) => ({ name, label: '', used_by: [] }));
  const logicOpen = isTabOpen(job, 'validation', 'logic');
  const check = toCheck(questions);
  const corrected = questions.filter((q) => q.edited);
  const shown = filter === 'check' ? check : filter === 'corrected' ? corrected : questions;

  async function setVariable(q: Question, value: string) {
    setSaving(q.id);
    try {
      await api.updateQuestion(job.id, q.id, { variables: value ? [value] : [] });     // API 11
      await refresh();
      showToast(`${q.id} corrected`);
    } catch (e) {
      showToast(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(null);
    }
  }

  return (
    <>
      <div className="card blk ctable" style={{ marginTop: 0 }}>
        <div className="blk-h">
          <h2>Questions and variables <SampleTag placeholder={mapping.placeholder} /></h2>
          <div className="filters">
            <button type="button" className="chip-btn" aria-pressed={filter === 'all'} onClick={() => setFilter('all')}>All · {questions.length}</button>
            <button type="button" className="chip-btn" aria-pressed={filter === 'check'} onClick={() => setFilter('check')}>To check · {check.length}</button>
            <button type="button" className="chip-btn" aria-pressed={filter === 'corrected'} onClick={() => setFilter('corrected')}>Corrected · {corrected.length}</button>
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>Q</th><th>Question</th><th>Variable</th><th>Status</th><th /></tr>
            </thead>
            <tbody>
              {shown.length === 0 && (
                <tr><td colSpan={5} className="meta">No questions in this list.</td></tr>
              )}
              {shown.map((q) => (
                <tr key={q.id} id={`q-${q.id}`} className={q.id === item ? 'focus' : undefined}>
                  <td><strong>{q.id}</strong></td>
                  <td>
                    {q.text}
                    {!q.edited && mappingWarnings(q).map((w) => <div key={w} className="meta warn-text">{w}</div>)}
                  </td>
                  <td style={{ width: 230 }}>
                    {q.type === 'DISPLAY' ? (
                      <span className="meta">—</span>
                    ) : q.variables.length > 1 ? (
                      <span className="mono" style={{ color: 'var(--dark-gray)' }}>{q.variables.join(', ')}</span>
                    ) : (
                      <VariablePicker
                        label={`Variable for ${q.id}`}
                        value={q.variables[0] ?? ''}
                        options={variables}
                        disabled={saving === q.id}
                        onPick={(name) => setVariable(q, name)}
                      />
                    )}
                  </td>
                  <td style={{ width: 130 }}><StatusText q={q} /></td>
                  <td style={{ width: 130, textAlign: 'right' }}>
                    {logicOpen ? (
                      <a className="btn btn-ghost btn-sm" href={linkTo(job.id, 'validation', 'logic', q.id)}>Logic &amp; R<Icon name="arrow" /></a>
                    ) : (
                      // Logic & R opens after "Go to Logic & R": ask first instead of jumping back to the top.
                      <button type="button" className="btn btn-ghost btn-sm" onClick={() => setAskFor(q.id)}>Logic &amp; R<Icon name="arrow" /></button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {mapping.warnings.map((w) => <p key={w} className="meta" style={{ marginTop: 10 }}>{w}</p>)}

      {check.length > 0 && (
        <div style={{ marginTop: 14 }}>
          <Notice tone="warn">
            {check.length} question{check.length === 1 ? '' : 's'} still marked “Check” or “Not in data”: {check.map((q) => q.id).join(', ')}. You can still go on.
          </Notice>
        </div>
      )}

      <ConfirmDialog
        open={askFor !== null}
        title="Open Logic & R?"
        confirmLabel={`Confirm mapping and open ${askFor ?? ''}`}
        onCancel={() => setAskFor(null)}
        onConfirm={async () => {
          if (job.steps.mapping !== 'done') await api.completeStep(job.id, 'mapping');   // API 27
          await refresh();
          const id = askFor ?? questions[0]?.id;
          setAskFor(null);
          goTo(job.id, 'validation', 'logic', id);
        }}
      >
        <p>Logic &amp; R opens once the mapping is confirmed. This marks Mapping as done and opens <strong>{askFor}</strong>.</p>
        <p className="meta">You can come back to Mapping and change a variable at any time.</p>
      </ConfirmDialog>

      <GoButton
        label="Go to Logic & R"
        onDone={async () => {
          if (job.steps.mapping !== 'done') await api.completeStep(job.id, 'mapping');   // API 27
          await refresh();
        }}
        onNext={() => goTo(job.id, 'validation', 'logic', questions[0]?.id)}
      />
    </>
  );
}
