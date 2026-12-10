// Shown on a step whose status is "stale": something it depends on changed, so its output is out of date.

import { Alert } from '@mantine/core';
import { IconRefreshAlert } from '@tabler/icons-react';

export function StaleNotice({ action }: { action: string }) {
  return (
    <Alert color="orange" radius="lg" title="This step is out of date" icon={<IconRefreshAlert size={20} />}>
      Something it depends on changed: a new upload, a question edit, new instructions or an earlier step run again. {action}
    </Alert>
  );
}
