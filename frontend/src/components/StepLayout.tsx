// The frame every step page uses:
//   header card: icon, "Step n of 6", title, description, status, small actions (e.g. Rebuild)
//   out-of-date notice
//   the page content
//   bottom bar (always in the same place): Back · progress · Next
//
// Next (or Finish on step 6) is the ONLY thing that marks a step "done" (API 27).
// It unlocks once the step has results (status ready or done).

import type { ReactNode } from 'react';
import { useState } from 'react';
import { Box, Button, Card, Group, Stack, Text, Title } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { IconArrowLeft, IconArrowRight, IconFlag } from '@tabler/icons-react';
import { api } from '../api/client';
import { hasResults, STEPS, type Job } from '../api/types';
import { goToStart } from '../hooks/useRoute';
import { COLORS } from '../theme';
import { StaleNotice } from './StaleNotice';
import { StatusBadge } from './StatusBadge';

/** What App.tsx gives every step page. */
export interface StepPageProps {
  job: Job;
  refresh: () => Promise<void>;          // reload the job after an action
  goToStep: (step: number) => void;
}

interface Props {
  job: Job;
  step: number;                          // 1-6
  icon: ReactNode;                       // a Tabler icon, size 26
  description: string;
  staleAction?: string;                  // what to do when stale, e.g. "Press Create JSON files."
  actions?: ReactNode;                   // small buttons top right (shown under the status)
  goToStep: (step: number) => void;
  refresh: () => Promise<void>;          // reload the job after Next marked the step done
  children: ReactNode;
}

export function StepLayout({ job, step, icon, description, staleAction, actions, goToStep, refresh, children }: Props) {
  const info = STEPS[step - 1];
  const status = job.steps[info.name];
  const prev = step > 1 ? STEPS[step - 2] : null;
  const next = step < STEPS.length ? STEPS[step] : null;
  const doneCount = STEPS.filter((s) => job.steps[s.name] === 'done').length;
  const [saving, setSaving] = useState(false);

  // Next / Finish: mark this step done (API 27), reload the job, then move on.
  async function completeAndGo(then: () => void) {
    setSaving(true);
    try {
      if (status !== 'done') {
        await api.completeStep(job.id, info.name);
        await refresh();
      }
      then();
    } catch (e) {
      notifications.show({ color: 'red', title: 'Could not finish this step', message: e instanceof Error ? e.message : String(e) });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Stack gap={0} style={{ flex: 1 }}>
      <Stack gap="lg" px={32} py={24} style={{ flex: 1 }} maw={1480} w="100%">
        <Card>
          <Group gap={18} wrap="nowrap" align="center">
            <div
              style={{
                width: 52, height: 52, borderRadius: 12, flexShrink: 0,
                background: COLORS.surface2, color: COLORS.primary,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
              }}
            >
              {icon}
            </div>
            <div style={{ flex: 1, minWidth: 0 }}>
              <Text fz={12} fw={700} tt="uppercase" c={COLORS.muted} style={{ letterSpacing: '0.1em' }}>
                Step {step} of {STEPS.length}
              </Text>
              <Title order={1} fz={26} lh={1.2} mt={2} mb={4}>{info.title}</Title>
              <Text fz={14} c={COLORS.muted}>{description}</Text>
            </div>
            <Stack gap={10} align="flex-end" style={{ flexShrink: 0 }}>
              <StatusBadge status={status} />
              {actions && <Group gap={8}>{actions}</Group>}
            </Stack>
          </Group>
        </Card>

        {status === 'stale' && staleAction && <StaleNotice action={staleAction} />}

        {children}
      </Stack>

      {/* Bottom bar: always the same place on every step */}
      <Box
        style={{
          position: 'sticky', bottom: 0, zIndex: 5,
          background: COLORS.surface, borderTop: `1px solid ${COLORS.border}`,
        }}
      >
        <Group h={68} px={32} gap={16} wrap="nowrap">
          {prev ? (
            <Button variant="default" size="md" leftSection={<IconArrowLeft size={16} />} onClick={() => goToStep(step - 1)}>
              Back: {prev.title}
            </Button>
          ) : (
            <Button variant="default" size="md" leftSection={<IconArrowLeft size={16} />} onClick={goToStart}>
              All jobs
            </Button>
          )}
          <Text fz={13} c={COLORS.muted} ta="center" style={{ flex: 1 }}>
            {doneCount} of {STEPS.length} steps done
          </Text>
          {next ? (
            <Button size="md" rightSection={<IconArrowRight size={16} />} disabled={!hasResults(status)}
              loading={saving} onClick={() => completeAndGo(() => goToStep(step + 1))}>
              Next: {next.title}
            </Button>
          ) : (
            <Button size="md" rightSection={<IconFlag size={16} />} disabled={!hasResults(status)}
              loading={saving} onClick={() => completeAndGo(() => {
                notifications.show({ color: 'teal', message: 'All 6 steps are done.' });
                goToStart();
              })}>
              Finish job
            </Button>
          )}
        </Group>
      </Box>
    </Stack>
  );
}
