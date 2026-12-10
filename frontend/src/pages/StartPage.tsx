// Start page: create a new job, or open / delete a recent one.
// Recent jobs show their progress, loaded from the backend (API 3) for each one.

import { useEffect, useState } from 'react';
import {
  ActionIcon, Button, Card, Group, Modal, SimpleGrid, Stack, Text, TextInput, Title, Tooltip,
} from '@mantine/core';
import { notifications } from '@mantine/notifications';
import { IconArrowRight, IconPlus, IconStack2, IconTrash } from '@tabler/icons-react';
import { api, ApiError } from '../api/client';
import { STEPS, type Job } from '../api/types';
import { ErrorNotice } from '../components/ErrorNotice';
import { addRecentJob, loadRecentJobs, removeRecentJob, type RecentJob } from '../hooks/recentJobs';
import { goToStep } from '../hooks/useRoute';
import { COLORS } from '../theme';
import { formatDate } from '../utils';

const SEGMENT_COLOR = { done: COLORS.primary, ready: '#E8B4CB', stale: COLORS.accent, not_started: COLORS.border };

export function StartPage() {
  const [studyName, setStudyName] = useState('');
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [recent, setRecent] = useState<RecentJob[]>(loadRecentJobs);
  const [jobs, setJobs] = useState<Record<string, Job>>({});        // full job per id, for progress
  const [toDelete, setToDelete] = useState<RecentJob | null>(null);   // job waiting for "Delete?"

  // Load each recent job's progress (API 3). Forget jobs the server no longer has.
  useEffect(() => {
    recent.forEach((r) => {
      api.getJob(r.id)
        .then((job) => setJobs((old) => ({ ...old, [job.id]: job })))
        .catch((e) => {
          if (e instanceof ApiError && e.status === 404) {
            removeRecentJob(r.id);
            setRecent(loadRecentJobs());
          }
        });
    });
  }, [recent]);

  async function createJob() {
    setCreating(true);
    setError(null);
    try {
      const job = await api.createJob(studyName.trim() || 'STUDY');     // API 2
      addRecentJob(job);
      goToStep(job.id, 1);
    } catch (e) {
      setError(e);
    } finally {
      setCreating(false);
    }
  }

  async function deleteJob(job: RecentJob) {
    setToDelete(null);
    try {
      await api.deleteJob(job.id);                                      // API 4
      notifications.show({ color: 'teal', message: `Job ${job.study_name} deleted.` });
    } catch (e) {
      if (!(e instanceof ApiError && e.status === 404)) {
        setError(e);
        return;
      }
    }
    removeRecentJob(job.id);
    setRecent(loadRecentJobs());
  }

  return (
    <Stack gap="xl" px={32} py={28} maw={1480} w="100%">
      {/* Hero: what the app does + start a new job */}
      <Card padding={32} style={{ background: `linear-gradient(135deg, ${COLORS.surface} 0%, ${COLORS.surface2} 100%)` }}>
        <Group gap={40} align="center" wrap="nowrap">
          <Stack gap={12} style={{ flex: 1 }}>
            <Group gap={10}>
              <div style={{ width: 36, height: 36, borderRadius: 10, background: COLORS.primary, color: '#fff', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <IconStack2 size={20} aria-hidden />
              </div>
              <Text fz={12} fw={700} tt="uppercase" c={COLORS.muted} style={{ letterSpacing: '0.12em' }}>NORC · Data Validation &amp; Cleaning</Text>
            </Group>
            <Title order={1} fz={34} lh={1.15}>Validate and clean survey data, step by step</Title>
            <Text fz={15} c={COLORS.muted} maw={560}>
              Upload a questionnaire and a data file, check the questions, and get R scripts that
              validate and clean the data. The LLM only ever sees questions and labels.
            </Text>
          </Stack>
          <Card padding="lg" w={380} style={{ flexShrink: 0 }}>
            <Text fw={700} fz={17} mb={4}>Start a new job</Text>
            <Text fz={13} c={COLORS.muted} mb="md">The study name is used in the names of downloaded files.</Text>
            <TextInput
              label="Study name"
              placeholder="e.g. DEMO"
              size="md"
              value={studyName}
              onChange={(e) => setStudyName(e.currentTarget.value)}
              onKeyDown={(e) => e.key === 'Enter' && createJob()}
            />
            <Button fullWidth size="md" mt="md" leftSection={<IconPlus size={18} />} onClick={createJob} loading={creating}>
              Create job
            </Button>
          </Card>
        </Group>
      </Card>

      <ErrorNotice error={error} />

      {/* Recent jobs */}
      <Stack gap="md">
        <Group justify="space-between">
          <Title order={2} fz={20}>Recent jobs</Title>
          <Text fz={13} c={COLORS.muted}>Kept in this browser</Text>
        </Group>
        {recent.length === 0 ? (
          <Card><Text c={COLORS.muted} fz={14}>No jobs yet. Create one above.</Text></Card>
        ) : (
          <SimpleGrid cols={{ base: 1, sm: 2, lg: 3 }} spacing="md">
            {recent.map((r) => {
              const job = jobs[r.id];
              const done = job ? STEPS.filter((s) => job.steps[s.name] === 'done').length : 0;
              return (
                <Card key={r.id}>
                  <Group justify="space-between" wrap="nowrap" mb={4}>
                    <Text fw={800} fz={18} truncate>{r.study_name}</Text>
                    <Tooltip label="Delete job">
                      <ActionIcon variant="subtle" color="red" aria-label={`Delete job ${r.study_name}`} onClick={() => setToDelete(r)}>
                        <IconTrash size={18} />
                      </ActionIcon>
                    </Tooltip>
                  </Group>
                  <Text fz={12} c={COLORS.muted} ff="monospace">{r.id}</Text>
                  <Text fz={12} c={COLORS.muted} mb="md">Created {formatDate(r.created_at)}</Text>

                  <Group gap={4} wrap="nowrap" mb={6}>
                    {STEPS.map((s) => (
                      <Tooltip key={s.name} label={`${s.number}. ${s.title}`}>
                        <div style={{ flex: 1, height: 8, borderRadius: 99, background: job ? SEGMENT_COLOR[job.steps[s.name]] : COLORS.border }} />
                      </Tooltip>
                    ))}
                  </Group>
                  <Text fz={12} c={COLORS.muted} mb="md">{job ? `${done} of ${STEPS.length} steps done` : 'Loading…'}</Text>

                  <Button variant="light" fullWidth rightSection={<IconArrowRight size={16} />} onClick={() => goToStep(r.id, 1)}>
                    Open
                  </Button>
                </Card>
              );
            })}
          </SimpleGrid>
        )}
      </Stack>

      <Modal opened={toDelete !== null} onClose={() => setToDelete(null)} title={<Text fw={700}>Delete this job?</Text>} radius="lg">
        <Text size="sm">
          Job <b>{toDelete?.study_name}</b> and all its files (uploads, scripts, reports) will be deleted on the server.
          This cannot be undone.
        </Text>
        <Group justify="flex-end" mt="lg">
          <Button variant="default" onClick={() => setToDelete(null)}>Cancel</Button>
          <Button color="red" onClick={() => toDelete && deleteJob(toDelete)}>Delete</Button>
        </Group>
      </Modal>
    </Stack>
  );
}
