// One row of an "Upload files" card (mockup class "fline"):
//   Questionnaire   .docx                            [Choose file]
//   Questionnaire   ✓ <file name> <size>  [Replace]
// Checks the file type and size in the browser first, then uploads with a progress %.

import { useRef, useState, type ReactNode } from 'react';
import { MAX_UPLOAD_BYTES } from '../api/client';
import { SHOW_FILE_WARNINGS } from '../config';
import { formatBytes } from '../utils';
import { Icon } from './Icon';
import { showToast } from './Toast';

export interface ShownFile {
  name: string;
  size_bytes: number;
  summary?: Record<string, string | number>;  // what the backend found in the file (step 1)
  warnings?: string[];                       // not shown while SHOW_FILE_WARNINGS (config.ts) is false
}

// Technical summary keys that are not shown to people.
const HIDDEN_KEYS = ['layout', 'lines_read'];

/** {questions_found: 126, with_routing: 80} -> "126 questions found · 80 with routing" */
function summaryText(summary: Record<string, string | number> = {}): string {
  return Object.entries(summary)
    .filter(([key, value]) => !HIDDEN_KEYS.includes(key) && value !== '')
    .map(([key, value]) => {
      const words = key.replace(/_/g, ' ');
      return typeof value === 'number' ? `${value.toLocaleString()} ${words}` : `${words}: ${value}`;
    })
    .join(' · ');
}

interface Props {
  label: ReactNode;                  // "Questionnaire"
  extensions: string[];              // [".docx"]
  hint?: string;                     // shown after the extensions, e.g. "optional"
  files: ShownFile[];                // what is uploaded now (empty = nothing yet)
  multiple?: boolean;
  disabled?: boolean;                // greys the button out
  onUpload?: (files: File[], onProgress: (percent: number) => void) => Promise<unknown>;
  action?: ReactNode;                // replaces the button (e.g. a link)
}

export function FileLine({ label, extensions, hint, files, multiple, disabled, onUpload, action }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState('');

  async function picked(list: FileList | null) {
    const chosen = Array.from(list ?? []);
    if (input.current) input.current.value = '';           // so the same file can be picked again
    if (!chosen.length || !onUpload) return;

    const bad = chosen.find((f) => !extensions.some((ext) => f.name.toLowerCase().endsWith(ext)));
    if (bad) return setError(`"${bad.name}" is not a ${extensions.join(' or ')} file.`);
    const big = chosen.find((f) => f.size > MAX_UPLOAD_BYTES);
    if (big) return setError(`"${big.name}" is ${formatBytes(big.size)}. The largest file allowed is ${formatBytes(MAX_UPLOAD_BYTES)}.`);

    setError('');
    setProgress(0);
    try {
      await onUpload(chosen, setProgress);
      showToast(`${chosen.map((f) => f.name).join(', ')} uploaded`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setProgress(null);
    }
  }

  const has = files.length > 0;
  return (
    <div className="fline">
      <strong>{label}</strong>
      <div className="fcell">
        {progress !== null ? (
          <span className="fname"><span className="spin" aria-hidden="true" />Uploading… {progress}%</span>
        ) : has ? (
          files.map((f) => (
            <div key={f.name}>
              <span className="fname">
                <span className="ok"><Icon name="check" /></span>
                <span>{f.name}</span>
                <span className="meta">{formatBytes(f.size_bytes)}</span>
              </span>
              {summaryText(f.summary) && <p className="meta fsum">{summaryText(f.summary)}</p>}
              {SHOW_FILE_WARNINGS && f.warnings?.map((w) => <p key={w} className="meta warn-text fsum">{w}</p>)}
            </div>
          ))
        ) : (
          <span className="meta" style={{ fontSize: 14 }}>{extensions.join(', ')}{hint ? ` · ${hint}` : ''}</span>
        )}
        {error && <span className="bad ferr">{error}</span>}
      </div>
      {action ?? (
        <>
          <input
            ref={input}
            type="file"
            hidden
            multiple={multiple}
            accept={extensions.join(',')}
            onChange={(e) => picked(e.target.files)}
          />
          <button
            type="button"
            className={has ? 'btn btn-ghost btn-sm' : 'btn btn-sm'}
            disabled={disabled || progress !== null}
            onClick={() => input.current?.click()}
          >
            {!has && <Icon name="upload" />}
            {has ? (multiple ? 'Add files' : 'Replace') : 'Choose file'}
          </button>
        </>
      )}
    </div>
  );
}
