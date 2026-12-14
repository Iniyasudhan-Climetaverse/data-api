// The dark "Go to ..." button at the bottom right of every tab.
// Clicking it is the ONLY thing that marks the tab done (✓): `onDone` saves that
// (API 27, or the browser for cleaning tabs), then the next tab opens.

import { useState } from 'react';
import { Icon } from './Icon';
import { showToast } from './Toast';

interface Props {
  label: string;                         // e.g. "Go to mapping"
  onDone: () => Promise<void> | void;    // mark the tab done
  onNext: () => void;                    // open the next tab
  disabled?: boolean;
  icon?: 'arrow' | 'check';
}

export function GoButton({ label, onDone, onNext, disabled, icon = 'arrow' }: Props) {
  const [busy, setBusy] = useState(false);

  async function click() {
    setBusy(true);
    try {
      await onDone();
      onNext();
    } catch (e) {
      showToast(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="tab-foot">
      <button type="button" className="btn btn-primary" disabled={disabled || busy} onClick={click}>
        {busy && <span className="spin" aria-hidden="true" />}
        {label}
        <Icon name={icon} />
      </button>
    </div>
  );
}
