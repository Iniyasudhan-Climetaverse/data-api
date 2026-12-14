// The Data validation tabs. Key = the tab in the address (/job/<id>/validation/<key>).

import type { TabPageProps } from '../SectionPage';
import { FilesTab } from './FilesTab';
import { LogicTab } from './LogicTab';
import { MappingTab } from './MappingTab';
import { ScriptTab } from './ScriptTab';

export const VALIDATION_PAGES: Record<string, (props: TabPageProps) => JSX.Element> = {
  files: FilesTab,
  mapping: MappingTab,
  logic: LogicTab,
  script: ScriptTab,
};
