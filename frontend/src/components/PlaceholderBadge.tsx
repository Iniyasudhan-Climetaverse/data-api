// Shown ONLY when a result says placeholder: true (the backend used a Dummy class).
// Never show it without the flag: when the real logic arrives the badge disappears by itself.

import { Badge, Tooltip } from '@mantine/core';

export function PlaceholderBadge({ placeholder }: { placeholder: boolean | undefined }) {
  if (!placeholder) return null;
  return (
    <Tooltip label="Sample output from placeholder logic. The real logic is not plugged in yet.">
      <Badge color="yellow" variant="filled" size="sm">
        Placeholder
      </Badge>
    </Tooltip>
  );
}
