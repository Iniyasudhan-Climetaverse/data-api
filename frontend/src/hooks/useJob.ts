// Loads one job (API 3) and lets any screen reload it after an action,
// so the step list and status badges are always what the backend says.

import { useCallback, useEffect, useState } from 'react';
import { api, ApiError } from '../api/client';
import type { Job } from '../api/types';

export function useJob(jobId: string) {
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  const refresh = useCallback(async () => {
    try {
      setJob(await api.getJob(jobId));
      setError(null);
    } catch (e) {
      setError(e as ApiError);
    }
  }, [jobId]);

  useEffect(() => {
    setJob(null);
    refresh();
  }, [refresh]);

  return { job, error, refresh };
}
