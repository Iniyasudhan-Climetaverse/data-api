// "Instructions for the AI" box on both Script tabs (APIs 15 and 21).
// Optional plain words for the LLM. The LLM only gets question text, variable names
// and labels plus this text: never respondents' answers.
// Saving new text makes an already generated script out of date (the backend marks it "stale").

import { useEffect, useState } from 'react';
import { Icon } from './Icon';
import { Notice } from './Notice';
import { showToast } from './Toast';

const MAX = 20000;

interface Props {
  label: string;                         // "Anything the validation script should know"
  placeholder: string;
  savedText: string;                     // what the backend has now
  scriptExists: boolean;                 // a script was generated: saving makes it out of date
  onSave: (text: string) => Promise<unknown>;
}

export function InstructionsCard({ label, placeholder, savedText, scriptExists, onSave }: Props) {
  const [text, setText] = useState(savedText);
  const [saving, setSaving] = useState(false);
  useEffect(() => setText(savedText), [savedText]);

  const dirty = text !== savedText;

  async function save(value: string) {
    setSaving(true);
    try {
      await onSave(value);
      showToast(value ? 'Instructions saved' : 'Instructions cleared');
    } catch (e) {
      showToast(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="card blk">
      <div className="blk-h">
        <h2><Icon name="spark" />Instructions for the AI <span className="count-chip">optional</span></h2>
        {savedText ? <span className="pill blue">Saved · used in the next script</span> : <span className="pill">Not set</span>}
      </div>
      <div className="instr-body">
        <div className="field">
          <label htmlFor={`instr-${label}`}>{label}</label>
          <textarea
            id={`instr-${label}`}
            value={text}
            maxLength={MAX}
            placeholder={placeholder}
            onChange={(e) => setText(e.target.value)}
          />
          <p className="hint">
            {text.length.toLocaleString()} / {MAX.toLocaleString()} characters · Plain words. The AI only sees question text,
            variable names and labels, never respondents’ answers.
          </p>
        </div>
        {scriptExists && dirty && (
          <Notice tone="warn">Saving new instructions makes the current script out of date. Click “Generate again” to use them.</Notice>
        )}
        <div className="instr-actions">
          {savedText && (
            <button type="button" className="btn btn-ghost btn-sm" disabled={saving} onClick={() => save('')}>Clear</button>
          )}
          <button type="button" className="btn btn-sm" disabled={!dirty || saving} onClick={() => save(text)}>
            {saving && <span className="spin" aria-hidden="true" />}Save instructions
          </button>
        </div>
      </div>
    </div>
  );
}
