// STEP 4 - Data validation (APIs 15-18).
// Instructions (optional) -> Generate validation.R (this also makes the Step 5 ambiguity list).
// Not done / out of date: a big Generate card. Done: results and a small "Rebuild" in the header.

import { useEffect, useState } from 'react';
import { Badge, Button, Card, Group, Table, Text, Tooltip } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { IconRefresh, IconShieldCheck } from '@tabler/icons-react';
import { api } from '../api/client';
import { hasResults } from '../api/types';
import { ActionCard } from '../components/ActionCard';
import { CodeBox } from '../components/CodeBox';
import { ErrorNotice } from '../components/ErrorNotice';
import { InstructionsBox } from '../components/InstructionsBox';
import { PlaceholderBadge } from '../components/PlaceholderBadge';
import { StatTiles } from '../components/StatTile';
import { StepLayout, type StepPageProps } from '../components/StepLayout';
import { COLORS } from '../theme';

export function Step4Validation({ job, refresh, goToStep }: StepPageProps) {
  const status = job.steps.validation;
  const result = job.validation_result;                // last ValidationResult (from API 3)
  const isDone = hasResults(status) && result !== null;
  const [unsaved, setUnsaved] = useState(false);       // instructions typed but not saved
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [script, setScript] = useState<string | null>(null);

  // Load the script text when the step is done (API 17).
  useEffect(() => {
    if (!hasResults(status)) return;
    setScript(null);
    api.getValidationScript(job.id).then(setScript).catch(setError);
  }, [job.id, status, result]);

  async function saveInstructions(text: string) {
    await api.saveValidationInstructions(job.id, text);              // API 15
    await refresh();
  }

  async function generate() {
    setGenerating(true);
    setError(null);
    try {
      await api.generateValidation(job.id);                          // API 16
      notifications.show({ color: 'teal', message: 'validation.R and the ambiguity list are ready.' });
      await refresh();
    } catch (e) {
      setError(e);
    } finally {
      setGenerating(false);
    }
  }

  return (
    <StepLayout
      job={job}
      step={4}
      icon={<IconShieldCheck size={26} />}
      goToStep={goToStep}
      refresh={refresh}
      description="Make validation.R: an R script you run on your laptop that lists the errors in the data. It never changes the data."
      staleAction="Generate validation.R again below."
      actions={isDone && (
        <>
          <PlaceholderBadge placeholder={result.placeholder} />
          <Tooltip label="Save or undo the instructions first" disabled={!unsaved}>
            <Button variant="default" size="sm" leftSection={<IconRefresh size={15} />} onClick={generate}
              loading={generating} disabled={unsaved}>
              Rebuild
            </Button>
          </Tooltip>
        </>
      )}
    >
      <InstructionsBox
        savedText={job.validation_instructions}
        placeholder="e.g. Treat 98 and 99 as refused. AGE must be 18-99."
        staleNote="Saving makes Steps 4-6 out of date."
        onSave={saveInstructions}
        onDirtyChange={setUnsaved}
      />

      {!isDone && (
        <ActionCard
          icon={<IconShieldCheck size={30} />}
          title={status === 'stale' ? 'Generate validation.R again' : 'Generate validation.R'}
          text="One section of checks per question. This also makes the ambiguity list (Step 5)."
          buttonLabel="Generate validation.R"
          onClick={generate}
          loading={generating}
          disabled={unsaved}
          hint={unsaved ? 'Save or undo the instructions first.' : undefined}
        />
      )}

      <ErrorNotice error={error} goToStep={goToStep} />

      {isDone && (
        <>
          <StatTiles stats={[
            { value: result.sections, label: 'Question sections' },
            { value: result.unclear.length, label: 'Could not decide', color: result.unclear.length ? COLORS.accent : COLORS.success },
            { value: result.used_instructions ? 'Yes' : 'No', label: 'Your instructions used' },
            { value: result.warnings.length, label: 'Warnings' },
          ]} />

          {result.unclear.length > 0 && (
            <Card padding={0}>
              <Group justify="space-between" p="md" style={{ borderBottom: `1px solid ${COLORS.border}` }}>
                <Group gap={10}>
                  <Text fw={700}>Questions the script could not decide</Text>
                  <Badge color="orange" variant="light">{result.unclear.length}</Badge>
                </Group>
                <Group gap="xs">
                  <Button size="xs" variant="default" onClick={() => goToStep(2)}>Fix in Step 2</Button>
                  <Button size="xs" variant="light" onClick={() => goToStep(5)}>Open ambiguity list</Button>
                </Group>
              </Group>
              <Table verticalSpacing="sm" horizontalSpacing="md">
                <Table.Tbody>
                  {result.unclear.map((u) => (
                    <Table.Tr key={u.question_id + u.reason} bg="#FFF7E8">
                      <Table.Td w={90} fw={800}>{u.question_id}</Table.Td>
                      <Table.Td><Text size="sm">{u.reason}</Text></Table.Td>
                    </Table.Tr>
                  ))}
                </Table.Tbody>
              </Table>
            </Card>
          )}

          <CodeBox
            fileName={result.script.name}
            text={script}
            onDownload={() => api.downloadValidationScript(job.id)}            // API 18
          />
        </>
      )}
    </StepLayout>
  );
}
