// The status of one step as a pill with a dot: Done / Ready: click Next / Out of date / Not started.

import { Badge } from '@mantine/core';
import type { StepStatus } from '../api/types';
import { STATUS_COLOR } from '../theme';

const LABEL: Record<StepStatus, string> = {
  not_started: 'Not started',
  ready: 'Ready: click Next',
  done: 'Done',
  stale: 'Out of date',
};

export function StatusBadge({ status }: { status: StepStatus }) {
  return (
    <Badge color={STATUS_COLOR[status]} variant="light" size="lg" tt="none" fw={700}
      leftSection={<span style={{ width: 7, height: 7, borderRadius: 99, background: 'currentColor', display: 'inline-block' }} />}>
      {LABEL[status]}
    </Badge>
  );
}
