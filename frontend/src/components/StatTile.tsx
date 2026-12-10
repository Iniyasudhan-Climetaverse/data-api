// A big number with a label, e.g. "14 Questions". Used in rows of tiles on the result screens.

import { Card, SimpleGrid, Text } from '@mantine/core';
import { COLORS } from '../theme';

export interface Stat {
  value: string | number;
  label: string;
  color?: string;          // e.g. COLORS.accent for warnings
}

export function StatTiles({ stats }: { stats: Stat[] }) {
  return (
    <SimpleGrid cols={{ base: 2, md: stats.length }} spacing={12}>
      {stats.map((s) => (
        <Card key={s.label} padding="md">
          <Text fz={30} fw={800} lh={1.15} c={s.color ?? COLORS.text}>{s.value}</Text>
          <Text fz={13} c={COLORS.muted}>{s.label}</Text>
        </Card>
      ))}
    </SimpleGrid>
  );
}
