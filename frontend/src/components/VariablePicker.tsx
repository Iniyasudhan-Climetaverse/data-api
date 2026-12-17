// A variable picker you can type in: click it, type part of a name or label, pick from the list.
//   [ Q4_1            v ]      type "pens" to find Q4_1 "Employer pension plan"
// Arrow keys + Enter work, Escape closes. The first entry clears the choice ("Not in data").

import { useEffect, useMemo, useRef, useState } from 'react';
import type { VariableInfo } from '../api/types';

const MAX_SHOWN = 60;       // the data file can have 2,000+ variables: show the best matches only

interface Props {
  value: string;                              // the chosen variable name, '' = none
  options: VariableInfo[];
  disabled?: boolean;
  label: string;                              // for screen readers
  onPick: (name: string) => void;
}

export function VariablePicker({ value, options, disabled, label, onPick }: Props) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState('');
  const [active, setActive] = useState(0);
  const box = useRef<HTMLDivElement>(null);

  // Close when clicking elsewhere.
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, [open]);

  const matches = useMemo(() => {
    const t = text.trim().toLowerCase();
    const list = t ? options.filter((o) => o.name.toLowerCase().includes(t) || o.label.toLowerCase().includes(t)) : options;
    // names that start with the text first
    const sorted = t ? [...list].sort((a, b) => Number(b.name.toLowerCase().startsWith(t)) - Number(a.name.toLowerCase().startsWith(t))) : list;
    return sorted;
  }, [options, text]);

  const shown = matches.slice(0, MAX_SHOWN);
  const rows: { name: string; label: string; used_by: string[] }[] = [{ name: '', label: 'Not in data', used_by: [] }, ...shown];

  function pick(name: string) {
    setOpen(false);
    setText('');
    if (name !== value) onPick(name);
  }

  function onKey(e: React.KeyboardEvent) {
    if (e.key === 'ArrowDown') { e.preventDefault(); setOpen(true); setActive((a) => Math.min(a + 1, rows.length - 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
    else if (e.key === 'Enter' && open) { e.preventDefault(); pick(rows[active]?.name ?? ''); }
    else if (e.key === 'Escape') { setOpen(false); setText(''); }
  }

  return (
    <div className="vpick" ref={box}>
      <input
        className="ed"
        role="combobox"
        aria-expanded={open}
        aria-label={label}
        disabled={disabled}
        value={open ? text : value}
        placeholder={open ? (value || 'Search a variable') : 'Not in data'}
        onFocus={() => { setOpen(true); setText(''); setActive(0); }}
        onChange={(e) => { setText(e.target.value); setOpen(true); setActive(1); }}
        onKeyDown={onKey}
      />
      {open && (
        <ul className="vpick-list" role="listbox">
          {rows.map((o, i) => (
            <li
              key={o.name || '_none'}
              role="option"
              aria-selected={o.name === value}
              className={`${i === active ? 'on' : ''}${o.name === '' ? ' none' : ''}`}
              onMouseEnter={() => setActive(i)}
              onMouseDown={(e) => { e.preventDefault(); pick(o.name); }}
            >
              <span className="mono">{o.name || o.label}</span>
              {o.name && <small>{o.label}{o.used_by.length ? ` · used by ${o.used_by.join(', ')}` : ''}</small>}
            </li>
          ))}
          {matches.length === 0 && <li className="empty">No variable matches “{text}”.</li>}
          {matches.length > MAX_SHOWN && <li className="empty">{matches.length - MAX_SHOWN} more. Type more letters to narrow.</li>}
        </ul>
      )}
    </div>
  );
}
