// "Add a check" for one question (Logic & R tab).
// The person picks a kind of check, fills the few boxes it needs and clicks Add (API 31).
// The checks are listed under the form and can be removed (API 32). They are written into
// validation.R inside this question's part the next time the script is generated.

import { useState } from 'react';
import { api } from '../api/client';
import type { CheckKind, CustomCheck, Question } from '../api/types';
import { Icon } from './Icon';
import { showToast } from './Toast';

const KINDS: { value: CheckKind; label: string; help: string }[] = [
  { value: 'valid_codes', label: 'Valid codes', help: 'Only these answers are allowed. Anything else is reported.' },
  { value: 'range', label: 'Range', help: 'Numbers must be between the lowest and the highest value.' },
  { value: 'not_empty', label: 'Not empty', help: 'Reported when someone who was asked left it blank.' },
  { value: 'asked_if', label: 'Asked if (routing)', help: 'Who should have been asked. Reports blank answers from those asked and answers from those not asked.' },
  { value: 'must_be_true', label: 'Must be true', help: 'A rule for those asked, e.g. Q2 <= Q1. Reported when it is not true.' },
];

/** "1, 2, 98" -> [1, 2, 98]; text codes stay text. */
export function parseCodes(text: string): (number | string)[] {
  return text.split(',').map((t) => t.trim()).filter(Boolean).map((t) => (Number.isFinite(Number(t)) ? Number(t) : t));
}

/** One line in plain words, e.g. "Valid codes: 1, 2, 3 (Q2_1)". */
export function describeCheck(c: CustomCheck): string {
  const where = c.variable ? ` · ${c.variable}` : '';
  const note = c.note ? ` · ${c.note}` : '';
  switch (c.kind) {
    case 'valid_codes': return `Valid codes: ${c.codes.join(', ')}${where}${note}`;
    case 'range': return `Range: ${c.low} to ${c.high}${where}${note}`;
    case 'not_empty': return `Not empty when asked${where}${note}`;
    case 'asked_if': return `Asked if ${c.condition}${where}${note}`;
    default: return `Must be true: ${c.condition}${where}${note}`;
  }
}

export function CheckPanel({ jobId, q, checks, refresh }: { jobId: string; q: Question; checks: CustomCheck[]; refresh: () => Promise<void> }) {
  const [kind, setKind] = useState<CheckKind>('valid_codes');
  const [variable, setVariable] = useState('');
  const [codes, setCodes] = useState('');
  const [low, setLow] = useState('');
  const [high, setHigh] = useState('');
  const [condition, setCondition] = useState('');
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);

  const mine = checks.filter((c) => c.question_id === q.id);
  const help = KINDS.find((k) => k.value === kind)?.help ?? '';

  function problem(): string | null {
    if (kind === 'valid_codes' && parseCodes(codes).length === 0) return 'Write at least one allowed code, e.g. 1, 2, 3.';
    if (kind === 'range') {
      if (low.trim() === '' || high.trim() === '' || Number.isNaN(Number(low)) || Number.isNaN(Number(high))) return 'Write the lowest and the highest number.';
      if (Number(low) > Number(high)) return 'The lowest number must not be bigger than the highest.';
    }
    if ((kind === 'asked_if' || kind === 'must_be_true') && !condition.trim()) return 'Write the condition, e.g. Q1 == 1.';
    return null;
  }

  async function add() {
    const bad = problem();
    if (bad) { showToast(bad); return; }
    setBusy(true);
    try {
      await api.addCheck(jobId, {                                           // API 31
        question_id: q.id, kind, variable,
        codes: kind === 'valid_codes' ? parseCodes(codes) : [],
        low: kind === 'range' ? Number(low) : null,
        high: kind === 'range' ? Number(high) : null,
        condition: kind === 'asked_if' || kind === 'must_be_true' ? condition.trim() : '',
        note: note.trim(),
      });
      await refresh();
      setCodes(''); setLow(''); setHigh(''); setCondition(''); setNote('');
      showToast(`Check added to ${q.id}. Generate validation.R again to use it.`);
    } catch (e) {
      showToast(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  async function remove(c: CustomCheck) {
    try {
      await api.removeCheck(jobId, c.id);                                   // API 32
      await refresh();
      showToast('Check removed.');
    } catch (e) {
      showToast(e instanceof Error ? e.message : String(e));
    }
  }

  return (
    <>
      <p className="sub-h" style={{ margin: '10px 0 0' }}>Your checks</p>
      {mine.length === 0 && <p className="meta">None yet. Add one below, e.g. only codes 1–5 allowed.</p>}
      {mine.map((c) => (
        <div className="lrow chk" key={c.id}>
          <strong>Check</strong>
          <span style={{ gridColumn: 'span 2' }}>{describeCheck(c)}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => remove(c)} aria-label="Remove this check" title="Remove"><Icon name="trash" /></button>
        </div>
      ))}

      <div className="lrow add">
        <strong>Add a check</strong>
        <select className="ed" value={kind} onChange={(e) => setKind(e.target.value as CheckKind)} aria-label="Check type">
          {KINDS.map((k) => <option key={k.value} value={k.value}>{k.label}</option>)}
        </select>
        <span className="meta">{help}</span>
        <span />
      </div>

      {q.variables.length > 1 && kind !== 'must_be_true' && (
        <div className="lrow add">
          <strong>For</strong>
          <select className="ed" value={variable} onChange={(e) => setVariable(e.target.value)} aria-label="Variable">
            <option value="">All {q.variables.length} variables</option>
            {q.variables.map((v) => <option key={v} value={v}>{v}</option>)}
          </select>
          <span className="meta">One variable or all of them</span>
          <span />
        </div>
      )}
      {kind === 'valid_codes' && (
        <div className="lrow add">
          <strong>Codes</strong>
          <input className="ed" value={codes} onChange={(e) => setCodes(e.target.value)} placeholder="1, 2, 3, 98" aria-label="Allowed codes" />
          <span className="meta">Separate with commas</span>
          <span />
        </div>
      )}
      {kind === 'range' && (
        <div className="lrow add">
          <strong>Between</strong>
          <span className="pair">
            <input className="ed" style={{ width: 90 }} value={low} onChange={(e) => setLow(e.target.value)} placeholder="Lowest" aria-label="Lowest" inputMode="decimal" />
            <input className="ed" style={{ width: 90 }} value={high} onChange={(e) => setHigh(e.target.value)} placeholder="Highest" aria-label="Highest" inputMode="decimal" />
          </span>
          <span className="meta">Both numbers are allowed</span>
          <span />
        </div>
      )}
      {(kind === 'asked_if' || kind === 'must_be_true') && (
        <div className="lrow add">
          <strong>Condition</strong>
          <input className="ed" value={condition} onChange={(e) => setCondition(e.target.value)} placeholder={kind === 'asked_if' ? 'Q1 == 1' : 'Q2 <= Q1'} aria-label="Condition" />
          <span className="meta">R with data variable names, e.g. Q1 %in% c(1, 2)</span>
          <span />
        </div>
      )}
      <div className="lrow add">
        <strong>Note</strong>
        <input className="ed" value={note} onChange={(e) => setNote(e.target.value)} placeholder="Optional, shown in the report" maxLength={120} aria-label="Note" />
        <span className="pair">
          <button type="button" className="btn btn-sm" disabled={busy} onClick={add}>
            {busy ? <span className="spin" aria-hidden="true" /> : <Icon name="plus" />}Add
          </button>
        </span>
        <span />
      </div>
    </>
  );
}
