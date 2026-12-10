// One upload card on the Upload screen: drag-and-drop box, progress bar, then what the backend found.

import { useState, type ReactNode } from 'react';
import { Badge, Card, Group, List, Progress, Stack, Text } from '@mantine/core';
import { Dropzone, type FileRejection } from '@mantine/dropzone';
import { notifications } from '@mantine/notifications';
import { IconCircleCheckFilled, IconCloudUpload, IconX } from '@tabler/icons-react';
import { MAX_UPLOAD_BYTES } from '../api/client';
import type { UploadedFile, UploadResult } from '../api/types';
import { COLORS } from '../theme';
import { formatBytes, labelOf } from '../utils';
import { ErrorNotice } from './ErrorNotice';
import { PlaceholderBadge } from './PlaceholderBadge';

interface Props {
  title: string;
  description: string;
  icon: ReactNode;
  accept: Record<string, string[]>;   // e.g. { 'application/octet-stream': ['.sav'] }
  acceptLabel: string;                // shown to the person, e.g. ".sav"
  required: boolean;
  multiple?: boolean;
  uploaded: UploadedFile[];           // files the job already has (from API 3)
  upload: (files: File[], onProgress: (percent: number) => void) => Promise<UploadResult[]>;
  onUploaded: () => Promise<void>;
}

export function FileCard(props: Props) {
  const { title, description, icon, accept, acceptLabel, required, multiple, uploaded, upload, onUploaded } = props;
  const [progress, setProgress] = useState<number | null>(null);   // null = not uploading
  const [results, setResults] = useState<UploadResult[]>([]);
  const [error, setError] = useState<unknown>(null);
  const uploading = progress !== null;

  async function handleFiles(files: File[]) {
    if (files.length === 0) return;
    setError(null);
    setResults([]);
    setProgress(0);
    try {
      setResults(await upload(files, setProgress));
      notifications.show({ color: 'teal', message: `${title} uploaded.` });
      await onUploaded();
    } catch (e) {
      setError(e);
    } finally {
      setProgress(null);
    }
  }

  function handleReject(rejections: FileRejection[]) {
    const r = rejections[0];
    if (!r) return;
    if (r.errors.some((e) => e.code === 'file-too-large')) {
      setError(`'${r.file.name}' is ${formatBytes(r.file.size)}. The largest file allowed is ${formatBytes(MAX_UPLOAD_BYTES)}.`);
    } else {
      setError(`'${r.file.name}' is not a ${acceptLabel} file.`);
    }
  }

  return (
    <Card>
      <Stack gap="md">
        <Group gap={12} wrap="nowrap">
          <div
            style={{
              width: 44, height: 44, borderRadius: 12, flexShrink: 0,
              background: COLORS.surface2, color: COLORS.primary,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}
          >
            {icon}
          </div>
          <div style={{ flex: 1, minWidth: 0 }}>
            <Text fw={700} fz={16}>{title}</Text>
            <Text fz={13} c={COLORS.muted}>{description}</Text>
          </div>
          <Badge variant={required ? 'filled' : 'light'} color={required ? 'plum' : 'gray'} tt="none">
            {required ? 'Required' : 'Optional'}
          </Badge>
        </Group>

        <Dropzone
          onDrop={handleFiles}
          onReject={handleReject}
          accept={accept}
          maxSize={MAX_UPLOAD_BYTES}
          multiple={multiple}
          loading={uploading}
          radius="md"
          style={{ borderColor: COLORS.border, background: COLORS.bg }}
        >
          <Group justify="center" gap={14} mih={84} style={{ pointerEvents: 'none' }} wrap="nowrap">
            <Dropzone.Accept><IconCloudUpload size={34} color={COLORS.primary} /></Dropzone.Accept>
            <Dropzone.Reject><IconX size={34} color="#C92A2A" /></Dropzone.Reject>
            <Dropzone.Idle><IconCloudUpload size={34} color={COLORS.primary} stroke={1.5} /></Dropzone.Idle>
            <div>
              <Text fz={14} fw={600}>
                {uploaded.length ? 'Drop a new file here to replace it' : `Drag ${multiple ? 'files' : 'the file'} here or click to choose`}
              </Text>
              <Text fz={12} c={COLORS.muted}>
                {acceptLabel} · up to {formatBytes(MAX_UPLOAD_BYTES)}{multiple ? ' · several at once' : ''}
              </Text>
            </div>
          </Group>
        </Dropzone>

        {uploading && (
          <Stack gap={4}>
            <Progress value={progress ?? 0} animated size="lg" radius="xl" />
            <Text size="xs" c={COLORS.muted}>{progress === 100 ? 'Checking the file…' : `Uploading… ${progress}%`}</Text>
          </Stack>
        )}

        <ErrorNotice error={error} />

        {/* files the job already has */}
        {uploaded.map((f) => (
          <Group key={f.stored_path} gap={10} wrap="nowrap" p={10}
            style={{ borderRadius: 12, background: '#ECF8F3' }}>
            <IconCircleCheckFilled size={20} color={COLORS.success} aria-hidden />
            <Text fz={14} fw={600} style={{ flex: 1, minWidth: 0 }} truncate>{f.original_name}</Text>
            <Text fz={12} c={COLORS.muted}>{formatBytes(f.size_bytes)}</Text>
          </Group>
        ))}

        {/* what the backend found in the file(s) just uploaded */}
        {results.map((r) => (
          <Stack key={r.file_name} gap={8}>
            <Group gap="xs">
              <Text size="sm" fw={700}>Found in {r.file_name}</Text>
              <PlaceholderBadge placeholder={r.placeholder} />
            </Group>
            <Group gap="xs">
              {Object.entries(r.summary).map(([key, value]) => (
                <Badge key={key} variant="light" color="plum" tt="none" size="lg">{labelOf(key)}: {value}</Badge>
              ))}
            </Group>
            {r.warnings.length > 0 && (
              <List size="sm" c="orange.9">
                {r.warnings.map((w) => <List.Item key={w}>{w}</List.Item>)}
              </List>
            )}
          </Stack>
        ))}
      </Stack>
    </Card>
  );
}
