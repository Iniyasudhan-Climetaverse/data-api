// Data cleaning · Cleaning actions.
//
// With the validation report (uploaded on Files, API 28): one row per problem it found, with the number
// of cases and a list of actions to pick from. A change is saved at once (API 29) and the cleaning
// does exactly that, for exactly those respondents.
// Without the report: the questions validation could not decide (API 19); the cleaning uses the default rules.

import { useEffect, useState } from 'react';
import { api } from '../../api/client';
import type { AmbiguityResult, CleaningIssue } from '../../api/types';
import { ComingSoon } from '../../components/ComingSoon';
import { GoButton } from '../../components/GoButton';
import { Icon } from '../../components/Icon';
import { ErrorNotice, Notice } from '../../components/Notice';
import { showToast } from '../../components/Toast';
import { goTo, linkTo } from '../../hooks/route';
import { markCleaningTabDone } from '../../progress';
import type { TabPageProps } from '../SectionPage';

function ReportActions({ jobId, issues, refresh }: { jobId: string; issues: CleaningIssue[]; refresh: () => Promise<void> }) {
  const [saving, setSaving] = useState<string | null>(null);

  async function choose(issue: CleaningIssue, action: string) {
    setSaving(issue.key);
    try {
      await api.saveCleaningActions(jobId, { [issue.key]: action });             // API 29
      await refresh();
      showToast(`${issue.question_id}: ${action}`);
    } catch (e) {
      showToast(e instanceof Error ? e.message : String(e));
    } finally {
      setSaving(null);
    }
  }

  const total = issues.reduce((n, i) => n + i.cases, 0);
  return (
    <div className="card blk ctable" style={{ marginTop: 0 }}>
      <div className="blk-h">
        <h2>Cleaning actions <span className="count-chip">{issues.length} problems · {total.toLocaleString()} cases from the report</span></h2>
        <span className="pair">
          <button type="button" className="btn btn-sm" disabled><Icon name="plus" />Add a cleaning action</button>
          <ComingSoon note="Adding your own action is not built yet. Use the instructions on the Script tab." />
        </span>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr><th>Question</th><th>Issue</th><th style={{ textAlign: 'right' }}>Cases</th><th>Action</th></tr>
          </thead>
          <tbody>
            {issues.map((i) => (
              <tr key={i.key}>
                <td><strong>{i.question_id}</strong>{i.variable !== i.question_id && <div className="meta mono">{i.variable}</div>}</td>
                <td>{i.issue}</td>
                <td style={{ textAlign: 'right' }}>{i.cases.toLocaleString()}</td>
                <td style={{ width: 320 }}>
                  <select
                    aria-label={`Action for ${i.question_id} ${i.issue}`}
                    value={i.action}
                    disabled={saving === i.key}
                    onChange={(e) => choose(i, e.target.value)}
                  >
                    {i.choices.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function DefaultRules({ jobId }: { jobId: string }) {
  const [list, setList] = useState<AmbiguityResult | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    api.getAmbiguities(jobId).then(setList).catch(setError);                       // API 19
  }, [jobId]);

  return (
    <>
      <Notice tone="info">
        No validation report uploaded, so the cleaning uses the default rules (blank answers given when not asked, codes not in
        the answer list, values outside the range). To choose an action for each problem, upload the report on{' '}
        <a href={linkTo(jobId, 'cleaning', 'files')}>Files</a>.
      </Notice>
      <ErrorNotice error={error} />
      <div className="card blk ctable">
        <div className="blk-h">
          <h2>Not cleaned by the default rules <span className="count-chip">{list ? `${list.items.length} open questions from validation` : 'loading…'}</span></h2>
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Question</th><th>Why</th></tr></thead>
            <tbody>
              {list?.items.length === 0 && <tr><td colSpan={2} className="meta">None: every question can be cleaned by the rules.</td></tr>}
              {list?.items.map((it) => (
                <tr key={it.question_id + it.issue}>
                  <td><strong>{it.question_id}</strong></td>
                  <td>{it.issue}<div className="meta">{it.suggestion}</div></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

export function ActionsTab({ job, refresh }: TabPageProps) {
  return (
    <>
      {(job.cleaning_issues ?? []).length > 0
        ? <ReportActions jobId={job.id} issues={job.cleaning_issues} refresh={refresh} />
        : <DefaultRules jobId={job.id} />}
      <GoButton
        label="Go to merge"
        onDone={() => markCleaningTabDone(job.id, 'actions')}
        onNext={() => goTo(job.id, 'cleaning', 'merge')}
      />
    </>
  );
}
