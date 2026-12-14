// Data validation · Mapping (backend step 2, APIs 9-11).
// Every question with its data variable and a status. Pick another variable if the match is wrong.
// "Go to Logic & R" marks step 2 done (API 27).

import { useState } from 'react';
import { api } from '../../api/client';
import type { Question } from '../../api/types';
import { GoButton } from '../../components/GoButton';
import { Icon } from '../../components/Icon';
import { Notice } from '../../components/Notice';
import { SampleTag } from '../../components/SampleTag';
import { showToast } from '../../components/Toast';
import { goTo, linkTo } from '../../hooks/route';
import type { TabPageProps } from '../SectionPage';
import { knownVariables, STATUS_TEXT, statusOf, toCheck } from './questions';

type Filter = 'all' | 'check' | 'corrected';

export function StatusText({ q }: { q: Question }) {
  const s = statusOf(q);
  const good = s === 'mapped' || s === 'corrected';
  return (
    <span className={`st ${good ? 'ok' : 'chk'}`}>
      <Icon name={good ? 'check' : 'warn'} />{STATUS_TEXT[s]}
    </span>
  );
}

export function MappingTab({ job, refresh }: TabPageProps) {
  const [filter, setFilter] = useState<Filter>('all');
  const [saving, setSaving] = useState<string | null>(null);

  const mapping = job.mapping;
  if (!mapping) return <Notice tone="warn">The questions are not checked yet. Upload the questionnaire and the data file first.</Notice>;

  const questions = mapping.questions;
  const variables = knownVariables(questions);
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
                <tr key={q.id}>
                  <td><strong>{q.id}</strong></td>
                  <td>
                    {q.text}
                    {!q.edited && q.warnings.map((w) => <div key={w} className="meta warn-text">{w}</div>)}
                  </td>
                  <td style={{ width: 230 }}>
                    {q.type === 'DISPLAY' ? (
                      <span className="meta">—</span>
                    ) : q.variables.length > 1 ? (
                      <span className="mono" style={{ color: 'var(--dark-gray)' }}>{q.variables.join(', ')}</span>
                    ) : (
                      <select
                        className="ed"
                        aria-label={`Variable for ${q.id}`}
                        value={q.variables[0] ?? ''}
                        disabled={saving === q.id}
                        onChange={(e) => setVariable(q, e.target.value)}
                      >
                        <option value="">Not in data</option>
                        {variables.map((v) => <option key={v} value={v}>{v}</option>)}
                      </select>
                    )}
                  </td>
                  <td style={{ width: 130 }}><StatusText q={q} /></td>
                  <td style={{ width: 130, textAlign: 'right' }}>
                    <a className="btn btn-ghost btn-sm" href={linkTo(job.id, 'validation', 'logic', q.id)}>Logic &amp; R<Icon name="arrow" /></a>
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
