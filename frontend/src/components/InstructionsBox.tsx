// Optional free-text instructions for the LLM, with Save. Used by Steps 4 and 6.
// The text is only used the next time the step is generated.

import { useEffect, useState } from 'react';
import { Button, Card, Group, Text, Textarea } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { IconSparkles } from '@tabler/icons-react';
import { COLORS } from '../theme';
import { ErrorNotice } from './ErrorNotice';

const MAX_LENGTH = 20000;   // same limit as the backend (Instructions model)

interface Props {
  savedText: string;                              // what the backend has now (from the job)
  placeholder: string;
  staleNote: string;                              // e.g. "Saving makes Steps 4-6 out of date."
  onSave: (text: string) => Promise<void>;
  onDirtyChange: (dirty: boolean) => void;        // tells the page when there are unsaved changes
}

export function InstructionsBox({ savedText, placeholder, staleNote, onSave, onDirtyChange }: Props) {
  const [text, setText] = useState(savedText);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const dirty = text !== savedText;

  useEffect(() => setText(savedText), [savedText]);
  useEffect(() => onDirtyChange(dirty), [dirty, onDirtyChange]);

  async function save() {
    setSaving(true);
    setError(null);
    try {
      await onSave(text);
      notifications.show({ color: 'teal', message: 'Instructions saved.' });
    } catch (e) {
      setError(e);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <Group gap={10} mb={4}>
        <IconSparkles size={20} color={COLORS.primary} aria-hidden />
        <Text fw={700}>Instructions for the LLM</Text>
        <Text fz={13} c={COLORS.muted}>optional</Text>
      </Group>
      <Text size="sm" c={COLORS.muted} mb="sm">
        Plain words, e.g. special codes or rules for this study. The LLM only sees question text,
        variable names and labels, never respondents' answers.
      </Text>
      <Textarea
        value={text}
        onChange={(e) => setText(e.currentTarget.value)}
        placeholder={placeholder}
        autosize
        minRows={3}
        maxRows={12}
        maxLength={MAX_LENGTH}
        radius="md"
      />
      <Group justify="space-between" mt="sm">
        <Text size="xs" c={COLORS.muted}>
          {text.length.toLocaleString()} / {MAX_LENGTH.toLocaleString()} characters
          {dirty && ' · not saved yet'} · {staleNote}
        </Text>
        <Group gap="xs">
          {dirty && <Button size="xs" variant="subtle" onClick={() => setText(savedText)}>Undo</Button>}
          <Button size="sm" onClick={save} loading={saving} disabled={!dirty}>Save instructions</Button>
        </Group>
      </Group>
      <ErrorNotice error={error} />
    </Card>
  );
}
