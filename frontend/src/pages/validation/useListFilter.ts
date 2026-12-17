// The All / To check / Corrected buttons of the Mapping and Logic & R lists.
//
//   A button the person clicks is remembered (in this browser tab) and stays selected when they
//   go to another tab and come back, until they click another button (e.g. All).
//   A list opened from a link with ?show=... (the Script tab's "Your corrections" box) is only
//   shown that way for this visit: leave the page and it is gone.

import { useEffect, useState } from 'react';

export type Filter = 'all' | 'check' | 'corrected';

function load(key: string): Filter {
  try {
    const v = sessionStorage.getItem(key);
    return v === 'check' || v === 'corrected' ? v : 'all';
  } catch {
    return 'all';
  }
}

/** [filter in use, click handler for the buttons, showAll for one visit (e.g. to bring a row into view)] */
export function useListFilter(jobId: string, tab: 'mapping' | 'logic') {
  const key = `norc-dvc-list-filter-${tab}-${jobId}`;
  const [chosen, setChosen] = useState<Filter>(() => load(key));    // clicked by the person: kept
  const [linked, setLinked] = useState<Filter | null>(null);        // set by a link: this visit only

  const show = new URLSearchParams(window.location.search).get('show');
  useEffect(() => {
    if (show === 'corrected' || show === 'check') setLinked(show);
  }, [show]);

  function choose(f: Filter) {
    setLinked(null);
    setChosen(f);
    try { sessionStorage.setItem(key, f); } catch { /* storage not available: the choice is kept only while this page is open */ }
  }

  return [linked ?? chosen, choose, () => setLinked('all')] as const;
}
