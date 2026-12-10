// The white bar at the top: app name, and the open job's study name.

import { Badge, Group, Text } from '@mantine/core';
import { COLORS } from '../theme';

export function TopBar({ studyName, jobId }: { studyName?: string; jobId?: string }) {
  return (
    <Group h={64} px={32} gap={12} wrap="nowrap">
      <Text fw={800} fz={18}>DVC</Text>
      <Text fz={13} c={COLORS.muted}>Data Validation &amp; Cleaning</Text>
      <div style={{ flex: 1 }} />
      {studyName && (
        <Group gap={8} wrap="nowrap">
          <Text fz={12} c={COLORS.muted} ff="monospace">{jobId}</Text>
          <Badge size="lg" variant="light" color="plum" tt="none" fw={700}>Study · {studyName}</Badge>
        </Group>
      )}
    </Group>
  );
}
