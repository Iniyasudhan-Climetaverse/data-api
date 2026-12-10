// Side panel to change one question's type, data variables and base (API 11).
// Only the fields that changed are sent.

import { useEffect, useState } from 'react';
import {
  Alert, Badge, Button, Drawer, Group, List, Select, Stack, TagsInput, Text, TextInput,
} from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { api } from '../api/client';
import { QUESTION_TYPES, type Question, type QuestionType, type QuestionUpdate } from '../api/types';
import { ErrorNotice } from '../components/ErrorNotice';

interface Props {
  jobId: string;
  question: Question | null;               // null = panel closed
  onClose: () => void;
  onSaved: () => void;
}

export function QuestionEditor({ jobId, question, onClose, onSaved }: Props) {
  const [type, setType] = useState<QuestionType>('UNKNOWN');
  const [variables, setVariables] = useState<string[]>([]);
  const [base, setBase] = useState('');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);

  // Fill the form each time another question is opened.
  useEffect(() => {
    if (!question) return;
    setType(question.type);
    setVariables(question.variables);
    setBase(question.base);
    setError(null);
  }, [question]);

  if (!question) return <Drawer opened={false} onClose={onClose}>{null}</Drawer>;

  // Only send what changed.
  const changes: QuestionUpdate = {};
  if (type !== question.type) changes.type = type;
  if (variables.join('|') !== question.variables.join('|')) changes.variables = variables;
  if (base.trim() !== question.base) changes.base = base.trim();
  const hasChanges = Object.keys(changes).length > 0;

  async function save() {
    if (!question) return;
    setSaving(true);
    setError(null);
    try {
      await api.updateQuestion(jobId, question.id, changes);   // API 11
      notifications.show({ color: 'teal', message: `${question.id} saved.` });
      onSaved();
    } catch (e) {
      setError(e);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Drawer opened onClose={onClose} position="right" size="lg" title={<Text fw={700} size="lg">Question {question.id}</Text>}>
      <Stack gap="md">
        <Text>{question.text || <i>(no question text)</i>}</Text>

        {question.warnings.length > 0 && (
          <Alert color="yellow" title="Please check">
            <List size="sm">
              {question.warnings.map((w) => <List.Item key={w}>{w}</List.Item>)}
            </List>
          </Alert>
        )}

        <Select
          label="Question type"
          description="Tells the scripts how to check the answers."
          data={QUESTION_TYPES}
          value={type}
          onChange={(v) => v && setType(v as QuestionType)}
          allowDeselect={false}
        />

        <TagsInput
          label="Data variables"
          description="Columns in the .sav file that hold the answers. Press Enter, comma or space after each name."
          placeholder={variables.length ? '' : 'e.g. Q3_1'}
          value={variables}
          onChange={setVariables}
          splitChars={[',', ' ']}
          clearable
        />
        {variables.length === 0 && type !== 'DISPLAY' && (
          <Text size="xs" c="red">No variables: this question cannot be checked.</Text>
        )}

        <TextInput
          label="Base (who is asked)"
          description="ALL = everyone. Otherwise a condition, e.g. Q1 %in% c(1, 2)"
          value={base}
          onChange={(e) => setBase(e.currentTarget.value)}
          styles={{ input: { fontFamily: 'monospace' } }}
          rightSectionWidth={70}
          rightSection={
            <Button size="compact-xs" variant="subtle" onClick={() => setBase('ALL')}>ALL</Button>
          }
        />

        {question.edited && <Badge color="teal" variant="light" w="fit-content">Changed by a person</Badge>}

        <Alert color="blue" variant="light">
          Saving makes Steps 3-6 out of date. They have to be run again.
        </Alert>

        <ErrorNotice error={error} />

        <Group justify="flex-end">
          <Button variant="default" onClick={onClose}>Cancel</Button>
          <Button onClick={save} loading={saving} disabled={!hasChanges}>Save</Button>
        </Group>
      </Stack>
    </Drawer>
  );
}
