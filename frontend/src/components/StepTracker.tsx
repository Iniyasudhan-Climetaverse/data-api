// The 6 steps across the top, joined by lines.
// Each circle shows the step's status (done / out of date / not started); the open step has a ring.
// A step gets its check mark only after the user clicks Next on it.
// A step is locked until the step before it is done (Next clicked) or out of date.

import { Group, Text, Tooltip, UnstyledButton } from '@mantine/core';
import { IconCheck, IconLock, IconRefresh } from '@tabler/icons-react';
import { STEPS, type Job } from '../api/types';
import { COLORS } from '../theme';

/** True when step `n` cannot be opened yet. */
export function isLocked(job: Job, n: number): boolean {
  if (n === 1) return false;
  const before = job.steps[STEPS[n - 2].name];
  return before === 'not_started' || before === 'ready';
}

interface Props {
  job: Job;
  current: number;
  onOpen: (step: number) => void;
}

export function StepTracker({ job, current, onOpen }: Props) {
  return (
    <Group gap={12} wrap="nowrap" px={32} pt={6} pb={20}>
      {STEPS.map((s, i) => {
        const status = job.steps[s.name];
        const locked = isLocked(job, s.number);
        const isCurrent = s.number === current;
        const isLast = i === STEPS.length - 1;

        // Circle look by status
        let circle: React.CSSProperties = { background: COLORS.surface2, color: COLORS.muted };
        let inner: React.ReactNode = locked ? <IconLock size={14} aria-hidden /> : s.number;
        let hint = locked ? 'Locked: finish the step before it' : 'Not started';
        if (status === 'done') {
          circle = { background: COLORS.primary, color: '#FFFFFF' };
          inner = <IconCheck size={15} stroke={3} aria-hidden />;
          hint = 'Done';
        } else if (status === 'ready') {
          circle = { background: COLORS.surface2, color: COLORS.primary, border: `2px solid ${COLORS.primary}` };
          hint = 'Ready: check it and click Next';
        } else if (status === 'stale') {
          circle = { background: '#FFF1E8', color: COLORS.accent, border: `2px solid ${COLORS.accent}` };
          inner = <IconRefresh size={14} stroke={2.5} aria-hidden />;
          hint = 'Out of date: run it again';
        } else if (!locked) {
          circle = { background: COLORS.surface, color: COLORS.primary, border: `2px solid ${COLORS.primary}` };
        }
        if (isCurrent) circle = { ...circle, boxShadow: `0 0 0 4px ${COLORS.primary}33` };

        const lineDone = status === 'done';

        return (
          <Group key={s.number} gap={10} wrap="nowrap" style={{ flex: isLast ? '0 0 auto' : '1 1 0', minWidth: 0 }}>
            <Tooltip label={`Step ${s.number}: ${hint}`} withArrow>
              <UnstyledButton
                onClick={() => !locked && onOpen(s.number)}
                disabled={locked}
                aria-current={isCurrent ? 'step' : undefined}
                aria-label={`Step ${s.number}, ${s.title}: ${hint}`}
                style={{ display: 'flex', alignItems: 'center', gap: 10, cursor: locked ? 'not-allowed' : 'pointer' }}
              >
                <span
                  style={{
                    width: 30, height: 30, borderRadius: 999, flexShrink: 0, boxSizing: 'border-box',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                    fontSize: 13, fontWeight: 700, ...circle,
                  }}
                >
                  {inner}
                </span>
                <Text
                  fz={13}
                  fw={isCurrent ? 800 : 600}
                  c={locked ? COLORS.muted : COLORS.text}
                  style={{ whiteSpace: 'nowrap' }}
                >
                  {s.title}
                </Text>
              </UnstyledButton>
            </Tooltip>
            {!isLast && (
              <div style={{ flex: 1, minWidth: 16, height: 2, borderRadius: 2, background: lineDone ? COLORS.primary : COLORS.border }} />
            )}
          </Group>
        );
      })}
    </Group>
  );
}
