// Which page is open, kept in the address bar so a reload or a shared link opens the same place:
//
//   /                                          Home (new study + the 2 latest studies)
//   /studies                                   All studies (search + dates)
//   /job/<job_id>/validation/<tab>             a Data validation tab   (files, mapping, logic, script)
//   /job/<job_id>/validation/logic/<question>  Logic & R for one question
//   /job/<job_id>/cleaning/<tab>               a Data cleaning tab     (files, actions, script)
//
// Clean addresses (no "#"): pages change with history.pushState, so the page does not reload.
// A click on any <a href="/..."> inside the app is handled here too.
// The web server must send index.html for every address (Vite does this; see README for production).

import { useEffect, useState } from 'react';

export type Section = 'validation' | 'cleaning';

export type Route =
  | { page: 'home' }
  | { page: 'studies' }
  | { page: 'job'; jobId: string; section: Section; tab: string; item?: string };

const JOB_ROUTE = /^\/job\/([0-9a-f]{12})\/(validation|cleaning)(?:\/([a-z]+))?(?:\/([^/]+))?\/?$/;
const EVENT = 'norc-dvc-route';

function readRoute(): Route {
  if (window.location.pathname.replace(/\/+$/, '') === '/studies') return { page: 'studies' };
  const m = window.location.pathname.match(JOB_ROUTE);
  if (!m) return { page: 'home' };
  return {
    page: 'job',
    jobId: m[1],
    section: m[2] as Section,
    tab: m[3] ?? 'files',
    item: m[4] ? decodeURIComponent(m[4]) : undefined,
  };
}

/** Link to a tab, e.g. linkTo(id, 'validation', 'logic', 'Q4') -> "/job/<id>/validation/logic/Q4" */
export function linkTo(jobId: string, section: Section, tab = 'files', item?: string): string {
  return `/job/${jobId}/${section}/${tab}${item ? `/${encodeURIComponent(item)}` : ''}`;
}

/** Opens an address inside the app without reloading the page. */
export function navigate(path: string): void {
  if (path !== window.location.pathname) window.history.pushState(null, '', path);
  window.dispatchEvent(new Event(EVENT));
}

export function goTo(jobId: string, section: Section, tab = 'files', item?: string): void {
  navigate(linkTo(jobId, section, tab, item));
}

export function goHome(): void {
  navigate('/');
}

/** Calls `listener` whenever the page changes (a link, Back/Forward, goTo). */
export function onRouteChange(listener: () => void): () => void {
  window.addEventListener(EVENT, listener);
  window.addEventListener('popstate', listener);
  return () => {
    window.removeEventListener(EVENT, listener);
    window.removeEventListener('popstate', listener);
  };
}

/** Old "#/job/..." bookmarks still work: turn them into the clean address once. */
function upgradeOldAddress(): void {
  const hash = window.location.hash;
  if (hash.startsWith('#/')) window.history.replaceState(null, '', hash.slice(1) || '/');
}

/** Plain left clicks on links to app pages: open them without reloading. */
function handleLinkClick(e: MouseEvent): void {
  if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
  const link = (e.target as HTMLElement).closest('a');
  const href = link?.getAttribute('href');
  if (!link || !href || !href.startsWith('/') || href.startsWith('/api') || link.target || link.hasAttribute('download')) return;
  e.preventDefault();
  navigate(href);
}

/** The current route. Updates when the address changes. */
export function useAppRoute(): Route {
  const [route, setRoute] = useState<Route>(() => {
    upgradeOldAddress();
    return readRoute();
  });
  useEffect(() => {
    const stop = onRouteChange(() => {
      setRoute(readRoute());
      window.scrollTo(0, 0);
    });
    document.addEventListener('click', handleLinkClick);
    return () => {
      stop();
      document.removeEventListener('click', handleLinkClick);
    };
  }, []);
  return route;
}
