// STEP 3 - Create JSON (APIs 12-14).
// Not done yet / out of date: a big "Create JSON files" card.
// Done: results (tiles, warnings, both files) and only a small "Rebuild" button in the header.

import { useEffect, useState } from 'react';
import { Alert, Button, Group, SegmentedControl, Text } from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { IconAlertTriangle, IconBraces, IconRefresh, IconShieldLock } from '@tabler/icons-react';
import { api } from '../api/client';
import { hasResults, type JsonKind } from '../api/types';
import { ActionCard } from '../components/ActionCard';
import { CodeBox } from '../components/CodeBox';
import { ErrorNotice } from '../components/ErrorNotice';
import { PlaceholderBadge } from '../components/PlaceholderBadge';
import { StatTiles } from '../components/StatTile';
import { StepLayout, type StepPageProps } from '../components/StepLayout';
import { COLORS } from '../theme';

const FILE_NAME: Record<JsonKind, string> = {
  questionnaire: 'questionnaire.json',
  sav_metadata: 'sav_metadata.json',
};

export function Step3Json({ job, refresh, goToStep }: StepPageProps) {
  const status = job.steps.json;
  const result = job.json_result;                 // last JsonResult (from API 3)
  const isDone = hasResults(status) && result !== null;
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [kind, setKind] = useState<JsonKind>('questionnaire');
  const [texts, setTexts] = useState<Record<JsonKind, string | null>>({ questionnaire: null, sav_metadata: null });

  // Load both files' text when the step is done (API 13). Not when stale: the backend would answer 409.
  useEffect(() => {
    if (!hasResults(status)) return;
    setTexts({ questionnaire: null, sav_metadata: null });
    (Object.keys(FILE_NAME) as JsonKind[]).forEach((k) => {
      api.getJsonText(job.id, k)
        .then((text) => setTexts((old) => ({ ...old, [k]: text })))
        .catch(setError);
    });
  }, [job.id, status, result]);

  async function create() {
    setCreating(true);
    setError(null);
    try {
      await api.createJson(job.id);                                  // API 12
      notifications.show({ color: 'teal', message: 'JSON files created.' });
      await refresh();
    } catch (e) {
      setError(e);
    } finally {
      setCreating(false);
    }
  }

  return (
    <StepLayout
      job={job}
      step={3}
      icon={<IconBraces size={26} />}
      goToStep={goToStep}
      refresh={refresh}
      description="Turn the checked questions and the data file's labels into two JSON files."
      staleAction="Create the JSON files again below."
      actions={isDone && (
        <>
          <PlaceholderBadge placeholder={result.placeholder} />
          <Button variant="default" size="sm" leftSection={<IconRefresh size={15} />} onClick={create} loading={creating}>
            Rebuild
          </Button>
        </>
      )}
    >
      {!isDone && (
        <ActionCard
          icon={<IconBraces size={30} />}
          title={status === 'stale' ? 'Create the JSON files again' : 'Create the JSON files'}
          text="Uses the questions as checked in Step 2. Questions, variable names and labels only, never respondents' answers."
          buttonLabel="Create JSON files"
          onClick={create}
          loading={creating}
        />
      )}

      <ErrorNotice error={error} goToStep={goToStep} />

      {isDone && (
        <>
          <StatTiles stats={[
            { value: result.question_count, label: 'Questions' },
            { value: result.variable_count, label: 'Variables' },
            { value: result.files.length, label: 'JSON files' },
            { value: result.warnings.length, label: 'Warnings', color: result.warnings.length ? COLORS.accent : COLORS.success },
          ]} />

          {result.warnings.map((w) => (
            <Alert key={w} color="orange" radius="lg" icon={<IconAlertTriangle size={20} />}>
              <Group justify="space-between" wrap="nowrap">
                <Text fz={14}>{w}</Text>
                <Button size="xs" variant="subtle" onClick={() => goToStep(2)}>Fix in Step 2 →</Button>
              </Group>
            </Alert>
          ))}

          <CodeBox
            fileName={FILE_NAME[kind]}
            text={texts[kind]}
            onDownload={() => api.downloadJson(job.id, kind)}                // API 14
            tabs={
              <SegmentedControl
                value={kind}
                onChange={(v) => setKind(v as JsonKind)}
                data={[
                  { value: 'questionnaire', label: 'questionnaire.json' },
                  { value: 'sav_metadata', label: 'sav_metadata.json' },
                ]}
                radius="md"
              />
            }
          />

          <Group gap={8}>
            <IconShieldLock size={16} color={COLORS.muted} aria-hidden />
            <Text fz={12} c={COLORS.muted}>These files are what the LLM reads in Steps 4 and 6. They never hold respondents' answers.</Text>
          </Group>
        </>
      )}
    </StepLayout>
  );
}
