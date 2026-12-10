// A button that downloads one file through a "download" API and shows the backend's error if it fails.

import { useState } from 'react';
import { Button, Stack, Text } from '@mantine/core';
import { IconDownload } from '@tabler/icons-react';

interface Props {
  label: string;
  onDownload: () => Promise<void>;
  variant?: 'filled' | 'default' | 'light';
  fullWidth?: boolean;
}

export function DownloadButton({ label, onDownload, variant = 'filled', fullWidth }: Props) {
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function click() {
    setDownloading(true);
    setError(null);
    try {
      await onDownload();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setDownloading(false);
    }
  }

  return (
    <Stack gap={4}>
      <Button onClick={click} loading={downloading} variant={variant} fullWidth={fullWidth}
        leftSection={<IconDownload size={16} />}>
        {label}
      </Button>
      {error && <Text size="xs" c="red">{error}</Text>}
    </Stack>
  );
}
