// The dark icon rail on the far left: logo, All jobs, the open job, API docs.

import { Stack, Tooltip, UnstyledButton } from '@mantine/core';
import { IconBook2, IconFolder, IconHome, IconStack2 } from '@tabler/icons-react';
import type { ReactNode } from 'react';
import { COLORS } from '../theme';

interface RailButtonProps {
  label: string;
  icon: ReactNode;
  active?: boolean;
  disabled?: boolean;
  onClick: () => void;
}

function RailButton({ label, icon, active, disabled, onClick }: RailButtonProps) {
  return (
    <Tooltip label={label} position="right" withArrow>
      <UnstyledButton
        aria-label={label}
        onClick={onClick}
        disabled={disabled}
        style={{
          width: 44, height: 44, borderRadius: 12,
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          color: active ? '#FFFFFF' : 'rgba(255,255,255,0.7)',
          background: active ? 'rgba(255,255,255,0.16)' : 'transparent',
          opacity: disabled ? 0.35 : 1,
        }}
      >
        {icon}
      </UnstyledButton>
    </Tooltip>
  );
}

interface Props {
  page: 'start' | 'job';
  onHome: () => void;
  onJob: () => void;
}

export function IconRail({ page, onHome, onJob }: Props) {
  return (
    <Stack align="center" gap={12} h="100%" py={18} style={{ background: COLORS.rail }}>
      <div
        style={{
          width: 42, height: 42, borderRadius: 12, marginBottom: 18,
          background: COLORS.primary, color: '#FFFFFF',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
        }}
      >
        <IconStack2 size={22} stroke={2} aria-hidden />
      </div>
      <RailButton label="All jobs" icon={<IconHome size={20} />} active={page === 'start'} onClick={onHome} />
      <RailButton label="Open job" icon={<IconFolder size={20} />} active={page === 'job'} disabled={page !== 'job'} onClick={onJob} />
      <div style={{ flex: 1 }} />
      <RailButton
        label="API docs (opens a new tab)"
        icon={<IconBook2 size={20} />}
        onClick={() => window.open('http://127.0.0.1:8000/docs', '_blank', 'noopener')}
      />
    </Stack>
  );
}
