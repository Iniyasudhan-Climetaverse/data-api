// The row of number cards at the top of a Script tab (mockup "kpi"):
//   QUESTIONS   CHECKS   YOUR CORRECTIONS   STILL TO CHECK
//   14          12       1                  4

import type { ReactNode } from 'react';

export interface KpiItem {
  label: string;
  value: ReactNode;
  sub?: string;
  tone?: 'good' | 'warn' | 'bad';
  small?: boolean;                  // smaller value text, for words like "Not generated yet"
  go?: { label: string; href?: string; onClick?: () => void };   // makes the whole card a link, e.g. { label: 'Open Mapping', href: '/job/..' }
}

export function KpiRow({ items }: { items: KpiItem[] }) {
  return (
    <dl className="sum-row" style={{ margin: 0 }}>
      {items.map((k) => (
        <div className={`card kpi${k.go ? ' has-link' : ''}`} key={k.label}>
          <dt>{k.label}</dt>
          <dd className={`big${k.tone ? ` ${k.tone}` : ''}`} style={k.small ? { fontSize: 20, marginTop: 8 } : undefined}>{k.go ? (
              <a className="kpi-num" title={k.go.label} href={k.go.href ?? '#'} onClick={k.go.onClick ? (e) => { e.preventDefault(); k.go!.onClick!(); } : undefined}>{k.value}</a>
            ) : k.value}
          </dd>
          {k.sub && <dd className="sub">{k.sub}</dd>}
        </div>
      ))}
    </dl>
  );
}
