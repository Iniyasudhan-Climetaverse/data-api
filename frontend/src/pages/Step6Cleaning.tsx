// STEP 6 - Data cleaning (APIs 21-26).
// Instructions (optional) -> Generate (cleaning.R, cleaning report .xlsx, cleaned .sav).
// Not done / out of date: a big Generate card. Done: results, 3 downloads, and a small "Rebuild" in the header.

import { useEffect, useState } from 'react';
import { Alert, Button, Card, Group, List, SimpleGrid, Table, Text, Tooltip } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { IconDatabase, IconFileSpreadsheet, IconRefresh, IconSparkles, IconWashMachine, IconAlertTriangle } from '@tabler/icons-react';
import { api } from '../api/client';
import { hasResults } from '../api/types';
import { ActionCard } from '../components/ActionCard';
import { CodeBox } from '../components/CodeBox';
import { DownloadButton } from '../components/DownloadButton';
import { ErrorNotice } from '../components/ErrorNotice';
import { InstructionsBox } from '../components/InstructionsBox';
import { PlaceholderBadge } from '../components/PlaceholderBadge';
import { StatTiles } from '../components/StatTile';
import { StepLayout, type StepPageProps } from '../components/StepLayout';
import { COLORS } from '../theme';
import { formatBytes } from '../utils';

export function Step6Cleaning({ job, refresh, goToStep }: StepPageProps) {
  const status = job.steps.cleaning;
  const result = job.cleaning_result;                  // last CleaningResult (from API 3)
  const isDone = hasResults(status) && result !== null;
  const [unsaved, setUnsaved] = useState(false);       // instructions typed but not saved
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [script, setScript] = useState<string | null>(null);

  // Load the script text when the step is done (API 23).
  useEffect(() => {
    if (!hasResults(status)) return;
    setScript(null);
    api.getCleaningScript(job.id).then(setScript).catch(setError);
  }, [job.id, status, result]);

  async function saveInstructions(text: string) {
    await api.saveCleaningInstructions(job.id, text);                // API 21
    await refresh();
  }

  async function generate() {
    setGenerating(true);
    setError(null);
    try {
      await api.generateCleaning(job.id);                            // API 22
      notifications.show({ color: 'teal', message: 'Cleaning script, report and cleaned data are ready.' });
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
      step={6}
      icon={<IconWashMachine size={26} />}
      goToStep={goToStep}
      refresh={refresh}
      description="Make cleaning.R, a cleaning report and a cleaned data file. Unlike validation, cleaning changes the data."
      staleAction="Generate the cleaning outputs again below."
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
        savedText={job.cleaning_instructions}
        placeholder="e.g. Blank answers of people who were not asked the question."
        staleNote="Saving makes Step 6 out of date."
        onSave={saveInstructions}
        onDirtyChange={setUnsaved}
      />

      {!isDone && (
        <ActionCard
          icon={<IconSparkles size={30} />}
          title={status === 'stale' ? 'Generate the cleaning outputs again' : 'Generate the cleaning outputs'}
          text="Makes cleaning.R, a cleaning report and a cleaned .sav. Questions still on the ambiguity list are not cleaned."
          buttonLabel="Generate cleaning outputs"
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
            { value: result.changes.length, label: 'Changes' },
            { value: result.warnings.length, label: 'Not cleaned', color: result.warnings.length ? COLORS.accent : COLORS.success },
            { value: result.used_instructions ? 'Yes' : 'No', label: 'Your instructions used' },
            { value: formatBytes(result.cleaned_data.size_bytes), label: 'Cleaned data' },
          ]} />

          {/* The 3 outputs */}
          <SimpleGrid cols={{ base: 1, md: 2 }} spacing="md">
            <Card>
              <Group gap={12} mb="md" wrap="nowrap">
                <IconFileSpreadsheet size={28} color={COLORS.primary} aria-hidden />
                <div><Text fw={700}>Cleaning report</Text><Text fz={13} c={COLORS.muted}>{result.report.name} · {formatBytes(result.report.size_bytes)}</Text></div>
              </Group>
              <DownloadButton label="Download report (.xlsx)" fullWidth onDownload={() => api.downloadCleaningReport(job.id)} />
            </Card>
            <Card>
              <Group gap={12} mb="md" wrap="nowrap">
                <IconDatabase size={28} color={COLORS.primary} aria-hidden />
                <div><Text fw={700}>Cleaned data</Text><Text fz={13} c={COLORS.muted}>{result.cleaned_data.name} · {formatBytes(result.cleaned_data.size_bytes)}</Text></div>
              </Group>
              <DownloadButton label="Download cleaned data (.sav)" fullWidth onDownload={() => api.downloadCleanedData(job.id)} />
            </Card>
          </SimpleGrid>

          {result.warnings.length > 0 && (
            <Alert color="orange" radius="lg" title="Not cleaned" icon={<IconAlertTriangle size={20} />}>
              <List size="sm">{result.warnings.map((w) => <List.Item key={w}>{w}</List.Item>)}</List>
              <Button size="xs" variant="white" color="orange" mt="sm" onClick={() => goToStep(5)}>Open ambiguity list</Button>
            </Alert>
          )}

          <Card padding={0}>
            <Text fw={700} p="md" style={{ borderBottom: `1px solid ${COLORS.border}` }}>What was changed</Text>
            {result.changes.length === 0 ? (
              <Text size="sm" c={COLORS.muted} p="md">No changes.</Text>
            ) : (
              <Table verticalSpacing="sm" horizontalSpacing="md">
                <Table.Thead>
                  <Table.Tr>
                    <Table.Th w={100}>Question</Table.Th>
                    <Table.Th w={120}>Variable</Table.Th>
                    <Table.Th>Action</Table.Th>
                    <Table.Th w={140} ta="right">Cases affected</Table.Th>
                  </Table.Tr>
                </Table.Thead>
                <Table.Tbody>
                  {result.changes.map((c) => (
                    <Table.Tr key={c.variable + c.action}>
                      <Table.Td fw={800}>{c.question_id}</Table.Td>
                      <Table.Td><Text size="sm" ff="monospace">{c.variable}</Text></Table.Td>
                      <Table.Td><Text size="sm">{c.action}</Text></Table.Td>
                      <Table.Td ta="right" fw={700}>{c.cases_affected}</Table.Td>
                    </Table.Tr>
                  ))}
                </Table.Tbody>
              </Table>
            )}
          </Card>

          <CodeBox
            fileName={result.script.name}
            text={script}
            onDownload={() => api.downloadCleaningScript(job.id)}                  // API 24
          />
        </>
      )}
    </StepLayout>
  );
}
