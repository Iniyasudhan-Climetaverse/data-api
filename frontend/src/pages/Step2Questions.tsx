// STEP 2 - Check questions (APIs 9 and 11).
// A table of all questions; click a row to change its type, variables or base.

import { useCallback, useEffect, useState } from 'react';
import {
  Alert, Badge, Card, Checkbox, Group, List, Loader, ScrollArea, Select, Table, Text, TextInput,
} from '@mantine/core';
import { IconAlertTriangle, IconChevronRight, IconListSearch, IconSearch } from '@tabler/icons-react';
import { api } from '../api/client';
import { QUESTION_TYPES, type MappingResult, type Question } from '../api/types';
import { ErrorNotice } from '../components/ErrorNotice';
import { PlaceholderBadge } from '../components/PlaceholderBadge';
import { StatTiles } from '../components/StatTile';
import { StepLayout, type StepPageProps } from '../components/StepLayout';
import { COLORS } from '../theme';
import { QuestionEditor } from './QuestionEditor';

/**
 * A question a person should look at: type not decided, no variables,
 * or warnings that nobody has looked at yet (once a person saved the question, its warnings count as seen).
 */
function needsAttention(q: Question): boolean {
  const notDecided = q.type === 'UNKNOWN' || (q.variables.length === 0 && q.type !== 'DISPLAY');
  return notDecided || (q.warnings.length > 0 && !q.edited);
}

export function Step2Questions({ job, refresh, goToStep }: StepPageProps) {
  const [mapping, setMapping] = useState<MappingResult | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [open, setOpen] = useState<Question | null>(null);          // question in the editor

  // filters
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState<string | null>(null);
  const [onlyAttention, setOnlyAttention] = useState(false);
  const [onlyEdited, setOnlyEdited] = useState(false);

  const load = useCallback(async () => {
    try {
      setMapping(await api.listQuestions(job.id));                   // API 9
      setError(null);
    } catch (e) {
      setError(e);
    }
  }, [job.id]);

  useEffect(() => {
    load();
  }, [load]);

  // After a save: close the panel, reload the table and the step statuses (3-6 become out of date).
  async function onSaved() {
    setOpen(null);
    await load();
    await refresh();
  }

  const questions = mapping?.questions ?? [];
  const text = search.trim().toLowerCase();
  const shown = questions.filter((q) =>
    (!text || q.id.toLowerCase().includes(text) || q.text.toLowerCase().includes(text)
      || q.variables.some((v) => v.toLowerCase().includes(text)))
    && (!typeFilter || q.type === typeFilter)
    && (!onlyAttention || needsAttention(q))
    && (!onlyEdited || q.edited));
  const attentionCount = questions.filter(needsAttention).length;
  const editedCount = questions.filter((q) => q.edited).length;
  const variableCount = questions.reduce((n, q) => n + q.variables.length, 0);

  return (
    <StepLayout
      job={job}
      step={2}
      icon={<IconListSearch size={26} />}
      goToStep={goToStep}
      refresh={refresh}
      description="Check each question's type, data variables and base (who is asked). Click a row to change it."
      actions={mapping && <PlaceholderBadge placeholder={mapping.placeholder} />}
    >
      <ErrorNotice error={error} goToStep={goToStep} />
      {!mapping && !error && <Loader color="plum" />}

      {mapping && (
        <>
          <StatTiles stats={[
            { value: questions.length, label: 'Questions' },
            { value: variableCount, label: 'Data variables' },
            { value: attentionCount, label: 'Need a look', color: attentionCount ? COLORS.accent : COLORS.success },
            { value: editedCount, label: 'Changed by a person' },
          ]} />

          {mapping.warnings.length > 0 && (
            <Alert color="yellow" radius="lg" title="About the whole file" icon={<IconAlertTriangle size={20} />}>
              <List size="sm">{mapping.warnings.map((w) => <List.Item key={w}>{w}</List.Item>)}</List>
            </Alert>
          )}

          <Card padding={0}>
            <Group p="md" align="flex-end" style={{ borderBottom: `1px solid ${COLORS.border}` }}>
              <TextInput
                label="Search"
                placeholder="Question id, text or variable"
                leftSection={<IconSearch size={16} />}
                value={search}
                onChange={(e) => setSearch(e.currentTarget.value)}
                w={280}
              />
              <Select
                label="Type"
                placeholder="All types"
                data={QUESTION_TYPES.map((t) => t.value)}
                value={typeFilter}
                onChange={setTypeFilter}
                clearable
                w={160}
              />
              <Checkbox label="Only those that need a look" checked={onlyAttention}
                onChange={(e) => setOnlyAttention(e.currentTarget.checked)} mb={8} />
              <Checkbox label="Only changed by a person" checked={onlyEdited}
                onChange={(e) => setOnlyEdited(e.currentTarget.checked)} mb={8} />
            </Group>

            <ScrollArea type="auto">
              <Table highlightOnHover verticalSpacing="sm" horizontalSpacing="md" miw={900}>
                <Table.Thead>
                  <Table.Tr>
                    <Table.Th w={80}>ID</Table.Th>
                    <Table.Th>Question</Table.Th>
                    <Table.Th w={130}>Type</Table.Th>
                    <Table.Th>Data variables</Table.Th>
                    <Table.Th>Base</Table.Th>
                    <Table.Th w={150}>Status</Table.Th>
                    <Table.Th w={40} />
                  </Table.Tr>
                </Table.Thead>
                <Table.Tbody>
                  {shown.map((q) => (
                    <Table.Tr
                      key={q.id}
                      onClick={() => setOpen(q)}
                      style={{ cursor: 'pointer' }}
                      bg={needsAttention(q) ? '#FFF7E8' : undefined}
                    >
                      <Table.Td fw={800}>{q.id}</Table.Td>
                      <Table.Td><Text size="sm" lineClamp={2}>{q.text}</Text></Table.Td>
                      <Table.Td>
                        <Badge color={q.type === 'UNKNOWN' ? 'red' : 'plum'} variant="light" tt="none">{q.type}</Badge>
                      </Table.Td>
                      <Table.Td>
                        {q.variables.length > 0
                          ? <Text size="sm" ff="monospace" lineClamp={2}>{q.variables.join(', ')}</Text>
                          : <Text size="sm" c={q.type === 'DISPLAY' ? COLORS.muted : 'red'}>none</Text>}
                      </Table.Td>
                      <Table.Td><Text size="sm" ff="monospace">{q.base}</Text></Table.Td>
                      <Table.Td>
                        <Group gap={4}>
                          {q.warnings.length > 0 && !q.edited && (
                            <Badge color="orange" variant="light" tt="none">
                              {q.warnings.length} warning{q.warnings.length > 1 ? 's' : ''}
                            </Badge>
                          )}
                          {q.edited && <Badge color="teal" variant="light" tt="none">Changed</Badge>}
                        </Group>
                      </Table.Td>
                      <Table.Td><IconChevronRight size={16} color={COLORS.muted} aria-hidden /></Table.Td>
                    </Table.Tr>
                  ))}
                </Table.Tbody>
              </Table>
            </ScrollArea>
            {shown.length === 0 && <Text c={COLORS.muted} size="sm" ta="center" py="md">No questions match the filters.</Text>}
          </Card>
        </>
      )}

      <QuestionEditor jobId={job.id} question={open} onClose={() => setOpen(null)} onSaved={onSaved} />
    </StepLayout>
  );
}
