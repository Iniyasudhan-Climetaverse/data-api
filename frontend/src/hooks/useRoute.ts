// Which page is open, kept in the address bar so a reload or a shared link opens the same place:
//
//   #/                         start page
//   #/job/<job_id>/step/<n>    step n (1-6) of a job

import { useEffect, useState } from 'react';

export type Route =
  | { page: 'start' }
  | { page: 'step'; jobId: string; step: number };

function readRoute(): Route {
  const match = window.location.hash.match(/^#\/job\/([0-9a-f]{12})\/step\/([1-6])$/);
  return match ? { page: 'step', jobId: match[1], step: Number(match[2]) } : { page: 'start' };
}

export function goToStart(): void {
  window.location.hash = '#/';
}

export function goToStep(jobId: string, step: number): void {
  window.location.hash = `#/job/${jobId}/step/${step}`;
}

/** The current route. Updates when the address changes (links, back button, goToStep). */
export function useRoute(): Route {
  const [route, setRoute] = useState<Route>(readRoute);
  useEffect(() => {
    const onChange = () => {
      setRoute(readRoute());
      window.scrollTo(0, 0);
    };
    window.addEventListener('hashchange', onChange);
    return () => window.removeEventListener('hashchange', onChange);
  }, []);
  return route;
}
