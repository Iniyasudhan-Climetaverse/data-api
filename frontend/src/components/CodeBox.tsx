// Read-only text (JSON or R) in a dark viewer, with Copy and Download. Used by Steps 3, 4 and 6.
// The page loads the text (a "copy" API) and passes it in; Download calls the matching "download" API.
// `tabs` (optional) is shown in the header instead of the file name, e.g. a switch between two files.

import { useState, type ReactNode } from 'react';
import { Button, Card, Group, Loader, ScrollArea, Text } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { IconCopy, IconDownload, IconFileCode } from '@tabler/icons-react';
import { COLORS } from '../theme';
import { copyText } from '../utils';
import { ErrorNotice } from './ErrorNotice';

interface Props {
  fileName: string;                      // e.g. "validation.R"
  text: string | null;                   // null = still loading
  onDownload: () => Promise<void>;
  tabs?: ReactNode;
  height?: number;
}

export function CodeBox({ fileName, text, onDownload, tabs, height = 460 }: Props) {
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function copy() {
    if (text === null) return;
    if (await copyText(text)) {
      notifications.show({ color: 'teal', message: `${fileName} copied to the clipboard.` });
    } else {
      notifications.show({ color: 'red', message: 'The browser did not allow copying. Use Download instead.' });
    }
  }

  async function download() {
    setDownloading(true);
    setError(null);
    try {
      await onDownload();
    } catch (e) {
      setError(e);
    } finally {
      setDownloading(false);
    }
  }

  const lineCount = text ? text.split('\n').length : 0;

  return (
    <Card padding={0} style={{ overflow: 'hidden' }}>
      <Group h={56} px={16} gap={8} wrap="nowrap" style={{ borderBottom: `1px solid ${COLORS.border}` }}>
        {tabs ?? (
          <Group gap={8} wrap="nowrap">
            <IconFileCode size={18} color={COLORS.primary} aria-hidden />
            <Text fw={700} fz={14} ff="monospace">{fileName}</Text>
          </Group>
        )}
        {text !== null && <Text fz={12} c={COLORS.muted}>{lineCount} lines</Text>}
        <div style={{ flex: 1 }} />
        <Button variant="default" size="sm" leftSection={<IconCopy size={15} />} onClick={copy} disabled={text === null}>Copy</Button>
        <Button size="sm" leftSection={<IconDownload size={15} />} onClick={download} loading={downloading}>Download</Button>
      </Group>
      {error !== null && <div style={{ padding: 12 }}><ErrorNotice error={error} /></div>}
      <div style={{ background: COLORS.codeBg }}>
        {text === null ? (
          <div style={{ padding: 24 }}><Loader size="sm" color="plum.2" /></div>
        ) : (
          <ScrollArea h={height} type="auto" scrollbarSize={8}>
            <pre
              style={{
                margin: 0, padding: '16px 20px', color: COLORS.codeText,
                fontFamily: 'JetBrains Mono, Consolas, monospace', fontSize: 13, lineHeight: 1.7,
              }}
            >
              {text}
            </pre>
          </ScrollArea>
        )}
      </div>
    </Card>
  );
}
