// A dark code box with line numbers and simple R colours (mockup "pre.code"),
// and an optional header: file name · n lines · [buttons].
//
//   <CodeView text={script} />                              just the code
//   <CodeView text={script} fileName="validation.R" onDownload={...} extra={<button/>} />

import type { ReactNode } from 'react';
import { copyText } from '../utils';
import { Icon } from './Icon';
import { showToast } from './Toast';

// ---------------------------------------------------------------- simple R colouring
const R_WORDS = /^(library|function|if|else|for|in|return|TRUE|FALSE|NULL|NA)$/;

/** Splits one line of R into coloured pieces: comment, strings, keywords, numbers. */
function colour(line: string): ReactNode[] {
  const parts: ReactNode[] = [];
  const hash = findComment(line);
  const code = hash >= 0 ? line.slice(0, hash) : line;
  const tokens = code.match(/"[^"]*"?|'[^']*'?|[A-Za-z_.][A-Za-z0-9_.]*|\d+(?:\.\d+)?|%in%|\s+|./g) ?? [];
  tokens.forEach((t, i) => {
    if (t.startsWith('"') || t.startsWith("'")) parts.push(<span key={i} className="s">{t}</span>);
    else if (R_WORDS.test(t) || t === '%in%') parts.push(<span key={i} className="k">{t}</span>);
    else if (/^\d/.test(t)) parts.push(<span key={i} className="nm">{t}</span>);
    else parts.push(t);
  });
  if (hash >= 0) parts.push(<span key="c" className="c">{line.slice(hash)}</span>);
  return parts;
}

/** Position of a "#" that starts a comment (not one inside a string), or -1. */
function findComment(line: string): number {
  let quote = '';
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (quote) {
      if (ch === quote) quote = '';
    } else if (ch === '"' || ch === "'") {
      quote = ch;
    } else if (ch === '#') {
      return i;
    }
  }
  return -1;
}

// ---------------------------------------------------------------- the box
interface Props {
  text: string | null;          // null = still loading
  fileName?: string;            // shows the header
  firstLine?: number;           // line number of the first line (default 1)
  onDownload?: () => Promise<void>;
  extra?: ReactNode;            // more buttons in the header, e.g. "Generate again"
  maxHeight?: number;
}

export function CodeView({ text, fileName, firstLine = 1, onDownload, extra, maxHeight }: Props) {
  const lines = (text ?? '').replace(/\n$/, '').split('\n');

  async function copy() {
    showToast((await copyText(text ?? '')) ? 'Copied' : 'Could not copy. Select the text and press Ctrl+C.');
  }
  async function download() {
    try {
      await onDownload?.();
    } catch (e) {
      showToast(e instanceof Error ? e.message : String(e));
    }
  }

  const box = text === null ? (
    <p className="blk-empty"><span className="spin" aria-hidden="true" /> Loading…</p>
  ) : (
    <pre className="code" style={{ counterReset: `ln ${firstLine - 1}`, maxHeight }}>
      {lines.map((l, i) => <span className="l" key={i}>{l ? colour(l) : ' '}</span>)}
    </pre>
  );

  if (!fileName) return box;
  return (
    <div className="card code-card blk">
      <div className="code-head">
        <code>{fileName}{text !== null && ` · ${lines.length} lines`}</code>
        <span className="code-actions">
          {extra}
          <button type="button" className="btn btn-sm" onClick={copy} disabled={text === null}><Icon name="copy" />Copy</button>
          {onDownload && (
            <button type="button" className="btn btn-primary btn-sm" onClick={download}><Icon name="download" />Download script</button>
          )}
        </span>
      </div>
      {box}
    </div>
  );
}
