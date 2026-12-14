// A coloured message box (mockup class "notice").
//   tone: info (grey) · warn (orange) · bad (red) · good (green)
// <ErrorNotice error={e} /> shows an API error the same way.

import type { ReactNode } from 'react';
import { Icon } from './Icon';

interface Props {
  tone?: 'info' | 'warn' | 'bad' | 'good';
  children: ReactNode;
}

export function Notice({ tone = 'info', children }: Props) {
  const icon = tone === 'good' ? 'check' : tone === 'info' ? 'spark' : 'warn';
  return (
    <div className={`notice${tone === 'info' ? '' : ` ${tone}`}`} role={tone === 'bad' ? 'alert' : undefined}>
      <Icon name={icon} />
      <span>{children}</span>
    </div>
  );
}

export function ErrorNotice({ error }: { error: unknown }) {
  if (!error) return null;
  const message = error instanceof Error ? error.message : String(error);
  return <Notice tone="bad">{message}</Notice>;
}
