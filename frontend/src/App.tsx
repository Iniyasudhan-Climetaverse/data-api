// The page layout ("Ocean Breeze" structure):
//   dark icon rail on the left · white top bar (with the 6-step tracker when a job is open) · the page
// Which page is open comes from the address bar (see hooks/useRoute.ts).

import { useEffect, type ReactNode } from 'react';
import { Alert, AppShell, Button, Loader, Stack } from '@mantine/core';
import { IconLock } from '@tabler/icons-react';
import { ErrorNotice } from './components/ErrorNotice';
import { IconRail } from './components/IconRail';
import type { StepPageProps } from './components/StepLayout';
import { isLocked, StepTracker } from './components/StepTracker';
import { TopBar } from './components/TopBar';
import { addRecentJob, removeRecentJob } from './hooks/recentJobs';
import { useJob } from './hooks/useJob';
import { goToStart, goToStep, useRoute } from './hooks/useRoute';
import { StartPage } from './pages/StartPage';
import { Step1Upload } from './pages/Step1Upload';
import { Step2Questions } from './pages/Step2Questions';
import { Step3Json } from './pages/Step3Json';
import { Step4Validation } from './pages/Step4Validation';
import { Step5Ambiguities } from './pages/Step5Ambiguities';
import { Step6Cleaning } from './pages/Step6Cleaning';
import { COLORS } from './theme';

// One page per step (1-6).
const STEP_PAGES: Record<number, (props: StepPageProps) => JSX.Element> = {
  1: Step1Upload,
  2: Step2Questions,
  3: Step3Json,
  4: Step4Validation,
  5: Step5Ambiguities,
  6: Step6Cleaning,
};

interface ShellProps {
  page: 'start' | 'job';
  header: ReactNode;
  headerHeight: number;
  onJob?: () => void;
  children: ReactNode;
}

/** The frame around every page: icon rail + top bar + content. */
function Shell({ page, header, headerHeight, onJob, children }: ShellProps) {
  return (
    <AppShell layout="alt" navbar={{ width: 76, breakpoint: 0 }} header={{ height: headerHeight }} padding={0}>
      <AppShell.Navbar withBorder={false}>
        <IconRail page={page} onHome={goToStart} onJob={onJob ?? (() => undefined)} />
      </AppShell.Navbar>
      <AppShell.Header style={{ borderColor: COLORS.border }}>{header}</AppShell.Header>
      <AppShell.Main style={{ background: COLORS.bg, display: 'flex', flexDirection: 'column' }}>
        {children}
      </AppShell.Main>
    </AppShell>
  );
}

function JobView({ jobId, step }: { jobId: string; step: number }) {
  const { job, error, refresh } = useJob(jobId);

  // Remember the job on the start page; forget it if the server no longer has it.
  useEffect(() => {
    if (job) addRecentJob(job);
    if (error?.status === 404) removeRecentJob(jobId);
  }, [job, error, jobId]);

  if (!job) {
    return (
      <Shell page="job" header={<TopBar />} headerHeight={64}>
        <Stack p={32} maw={700}>
          {error ? (
            <>
              <ErrorNotice error={error} />
              <Button variant="default" w="fit-content" onClick={goToStart}>Back to all jobs</Button>
            </>
          ) : (
            <Loader color="plum" />
          )}
        </Stack>
      </Shell>
    );
  }

  const open = (n: number) => goToStep(job.id, n);
  const Page = STEP_PAGES[step];

  return (
    <Shell
      page="job"
      headerHeight={120}
      onJob={() => open(step)}
      header={
        <>
          <TopBar studyName={job.study_name} jobId={job.id} />
          <StepTracker job={job} current={step} onOpen={open} />
        </>
      }
    >
      {isLocked(job, step) ? (
        <Stack p={32} maw={700}>
          <Alert color="gray" radius="lg" title={`Step ${step} is locked`} icon={<IconLock size={20} />}>
            Finish Step {step - 1} and click Next there first.
            <Button size="xs" variant="default" ml="sm" onClick={() => open(step - 1)}>Go to Step {step - 1}</Button>
          </Alert>
        </Stack>
      ) : (
        <Page job={job} refresh={refresh} goToStep={open} />
      )}
    </Shell>
  );
}

export default function App() {
  const route = useRoute();

  if (route.page === 'step') return <JobView jobId={route.jobId} step={route.step} />;
  return (
    <Shell page="start" header={<TopBar />} headerHeight={64}>
      <StartPage />
    </Shell>
  );
}
