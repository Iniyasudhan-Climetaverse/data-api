// STEP 1 - Upload files (APIs 5-8).

import { Alert, SimpleGrid } from '@mantine/core';
import { IconDatabase, IconFileText, IconFiles, IconInfoCircle, IconListCheck, IconUpload } from '@tabler/icons-react';
import { api } from '../api/client';
import { FileCard } from '../components/FileCard';
import { StepLayout, type StepPageProps } from '../components/StepLayout';

// What each upload box accepts. .sav files have no standard MIME type, so the extension decides.
const DOCX = { 'application/vnd.openxmlformats-officedocument.wordprocessingml.document': ['.docx'] };
const SAV = { 'application/octet-stream': ['.sav'], 'application/x-spss-sav': ['.sav'] };
const XLSX = { 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet': ['.xlsx'] };
const SAV_OR_CSV = { ...SAV, 'text/csv': ['.csv'] };

export function Step1Upload({ job, refresh, goToStep }: StepPageProps) {
  const id = job.id;

  return (
    <StepLayout
      job={job}
      step={1}
      icon={<IconUpload size={26} />}
      goToStep={goToStep}
      refresh={refresh}
      description="Upload the questionnaire and the data file. Validation rules and other source files are optional."
    >
      {job.mapping && (
        <Alert color="plum" variant="light" radius="lg" icon={<IconInfoCircle size={20} />}>
          Uploading the questionnaire or the data file again checks the questions again (Step 2), and
          your changes there are lost. Every upload makes Steps 3-6 out of date.
        </Alert>
      )}

      <SimpleGrid cols={{ base: 1, md: 2 }} spacing="lg">
        <FileCard
          title="Questionnaire"
          description="Word file with the questions, answer options and routing notes."
          icon={<IconFileText size={22} />}
          accept={DOCX}
          acceptLabel=".docx"
          required
          uploaded={job.questionnaire ? [job.questionnaire] : []}
          upload={async (files, onProgress) => [await api.uploadQuestionnaire(id, files[0], onProgress)]}
          onUploaded={refresh}
        />
        <FileCard
          title="Data file"
          description="SPSS file with one row per respondent."
          icon={<IconDatabase size={22} />}
          accept={SAV}
          acceptLabel=".sav"
          required
          uploaded={job.data ? [job.data] : []}
          upload={async (files, onProgress) => [await api.uploadData(id, files[0], onProgress)]}
          onUploaded={refresh}
        />
        <FileCard
          title="Validation rules"
          description="Excel file with extra rules for the checks."
          icon={<IconListCheck size={22} />}
          accept={XLSX}
          acceptLabel=".xlsx"
          required={false}
          uploaded={job.rules ? [job.rules] : []}
          upload={async (files, onProgress) => [await api.uploadRules(id, files[0], onProgress)]}
          onUploaded={refresh}
        />
        <FileCard
          title="Other source files"
          description="More data files, e.g. a sample or preload file."
          icon={<IconFiles size={22} />}
          accept={SAV_OR_CSV}
          acceptLabel=".sav or .csv"
          required={false}
          multiple
          uploaded={job.other_files}
          upload={(files, onProgress) => api.uploadOther(id, files, onProgress)}
          onUploaded={refresh}
        />
      </SimpleGrid>
    </StepLayout>
  );
}
