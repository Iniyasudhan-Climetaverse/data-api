// The Data cleaning tabs. Key = the tab in the address (/job/<id>/cleaning/<key>).

import type { TabPageProps } from '../SectionPage';
import { ActionsTab } from './ActionsTab';
import { CleaningFilesTab } from './FilesTab';
import { MergeTab } from './MergeTab';
import { OutputsTab } from './OutputsTab';
import { CleaningScriptTab } from './ScriptTab';

export const CLEANING_PAGES: Record<string, (props: TabPageProps) => JSX.Element> = {
  files: CleaningFilesTab,
  actions: ActionsTab,
  merge: MergeTab,
  outputs: OutputsTab,
  script: CleaningScriptTab,
};
