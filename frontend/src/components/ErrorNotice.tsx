// Shows a backend error ({"detail": "..."}) in red.
// For a 409 (a step done in the wrong order) it adds a button to open the missing step.

import { Alert, Button } from '@mantine/core';
import { IconAlertCircle } from '@tabler/icons-react';
import { ApiError } from '../api/client';

interface Props {
  error: unknown;
  goToStep?: (step: number) => void;
}

export function ErrorNotice({ error, goToStep }: Props) {
  if (!error) return null;
  const message = error instanceof Error ? error.message : String(error);
  const missingStep = error instanceof ApiError ? error.missingStep : null;

  return (
    <Alert color="red" radius="lg" title="Something went wrong" icon={<IconAlertCircle size={20} />}>
      {message}
      {missingStep && goToStep && (
        <Button size="xs" variant="white" color="red" ml="sm" onClick={() => goToStep(missingStep)}>
          Go to Step {missingStep}
        </Button>
      )}
    </Alert>
  );
}
