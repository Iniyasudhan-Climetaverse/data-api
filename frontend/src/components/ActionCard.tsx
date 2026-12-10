// The big call-to-action shown ONLY while a step still has to be run (not started or out of date).
// Once the step is done the page shows its results instead, and a small "Rebuild" button in the header.

import type { ReactNode } from 'react';
import { Button, Card, Group, Stack, Text, Title } from '@mantine/core';
import { COLORS } from '../theme';

interface Props {
  icon: ReactNode;
  title: string;
  text: string;
  buttonLabel: string;
  onClick: () => void;
  loading?: boolean;
  disabled?: boolean;
  hint?: string;            // small text under the button, e.g. why it is disabled
}

export function ActionCard({ icon, title, text, buttonLabel, onClick, loading, disabled, hint }: Props) {
  return (
    <Card padding="xl" style={{ background: `linear-gradient(135deg, ${COLORS.surface} 0%, ${COLORS.surface2} 100%)` }}>
      <Group gap={24} wrap="nowrap">
        <div
          style={{
            width: 64, height: 64, borderRadius: 18, flexShrink: 0,
            background: COLORS.primary, color: '#FFFFFF',
            display: 'flex', alignItems: 'center', justifyContent: 'center',
          }}
        >
          {icon}
        </div>
        <Stack gap={4} style={{ flex: 1 }}>
          <Title order={3} fz={20}>{title}</Title>
          <Text fz={14} c={COLORS.muted}>{text}</Text>
        </Stack>
        <Stack gap={6} align="flex-end">
          <Button size="lg" onClick={onClick} loading={loading} disabled={disabled}>{buttonLabel}</Button>
          {hint && <Text fz={12} c={COLORS.muted}>{hint}</Text>}
        </Stack>
      </Group>
    </Card>
  );
}
