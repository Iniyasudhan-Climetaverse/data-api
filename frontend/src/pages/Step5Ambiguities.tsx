// STEP 5 - Ambiguity list (APIs 19-20).
// The questions the validation script could not decide, for a person to decide.
// There is no Generate button here: the list is made together with validation.R in Step 4.

import { useEffect, useState } from 'react';
import { Alert, Button, Card, Loader, ScrollArea, Table, Text } from '@mantine/core';
import { IconCircleCheck, IconInfoCircle, IconQuestionMark } from '@tabler/icons-react';
import { api } from '../api/client';
import { hasResults, type AmbiguityResult } from '../api/types';
import { ActionCard } from '../components/ActionCard';
import { DownloadButton } from '../components/DownloadButton';
import { ErrorNotice } from '../components/ErrorNotice';
import { PlaceholderBadge } from '../components/PlaceholderBadge';
import { StatTiles } from '../components/StatTile';
import { StepLayout, type StepPageProps } from '../components/StepLayout';
import { COLORS } from '../theme';
import { formatBytes } from '../utils';

export function Step5Ambiguities({ job, refresh, goToStep }: StepPageProps) {
  const status = job.steps.ambiguity;
  const [list, setList] = useState<AmbiguityResult | null>(null);
  const [error, setError] = useState<unknown>(null);

  // Load the list when the step is done (API 19).
  useEffect(() => {
    if (!hasResults(status)) return;
    setList(null);
    api.getAmbiguities(job.id).then(setList).catch(setError);           // API 19
  }, [job.id, status, job.ambiguity_result]);

  const isDone = hasResults(status) && list !== null;

  return (
    <StepLayout
      job={job}
      step={5}
      icon={<IconQuestionMark size={26} />}
      goToStep={goToStep}
      refresh={refresh}
      description="Questions the validation script could not decide on its own. A to-do list for a person, not a list of faults."
      staleAction="A new list is made when you generate validation.R again in Step 4."
      actions={isDone && (
        <>
          <PlaceholderBadge placeholder={list.placeholder} />
          <DownloadButton label="ambiguities.xlsx" variant="default" onDownload={() => api.downloadAmbiguities(job.id)} />
        </>
      )}
    >
      {!hasResults(status) && (
        <ActionCard
          icon={<IconQuestionMark size={30} />}
          title="The list comes from Step 4"
          text="Generate validation.R in Step 4. That also makes this list."
          buttonLabel="Go to Step 4"
          onClick={() => goToStep(4)}
        />
      )}

      <ErrorNotice error={error} goToStep={goToStep} />
      {hasResults(status) && !list && !error && <Loader color="plum" />}

      {isDone && (
        <>
          <StatTiles stats={[
            { value: list.items.length, label: 'Questions to decide', color: list.items.length ? COLORS.accent : COLORS.success },
            { value: formatBytes(list.report.size_bytes), label: list.report.name },
          ]} />

          <Alert color="plum" variant="light" radius="lg" icon={<IconInfoCircle size={20} />}>
            To take a question off the list: fix it in Step 2, then create the JSON (Step 3) and generate
            validation.R (Step 4) again. Or download the Excel file and write the decision in its Decision column.
          </Alert>

          {list.items.length === 0 ? (
            <Alert color="teal" radius="lg" title="Nothing to decide" icon={<IconCircleCheck size={20} />}>
              The validation script could decide every question.
            </Alert>
          ) : (
            <Card padding={0}>
              <ScrollArea type="auto">
                <Table verticalSpacing="md" horizontalSpacing="md" miw={900}>
                  <Table.Thead>
                    <Table.Tr>
                      <Table.Th w={90}>Question</Table.Th>
                      <Table.Th>Question text</Table.Th>
                      <Table.Th>What is unclear</Table.Th>
                      <Table.Th>Suggestion</Table.Th>
                      <Table.Th w={130} />
                    </Table.Tr>
                  </Table.Thead>
                  <Table.Tbody>
                    {list.items.map((item) => (
                      <Table.Tr key={item.question_id + item.issue} bg="#FFF7E8">
                        <Table.Td fw={800}>{item.question_id}</Table.Td>
                        <Table.Td><Text size="sm">{item.question_text}</Text></Table.Td>
                        <Table.Td><Text size="sm">{item.issue}</Text></Table.Td>
                        <Table.Td><Text size="sm" c={COLORS.muted}>{item.suggestion}</Text></Table.Td>
                        <Table.Td>
                          <Button size="xs" variant="light" onClick={() => goToStep(2)}>Fix in Step 2</Button>
                        </Table.Td>
                      </Table.Tr>
                    ))}
                  </Table.Tbody>
                </Table>
              </ScrollArea>
            </Card>
          )}
        </>
      )}
    </StepLayout>
  );
}
