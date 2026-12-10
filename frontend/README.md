# NORC DVC – frontend

Vite + React + TypeScript + Mantine, "Rose Plum" theme on the "Ocean Breeze" layout
(chosen from the design canvas). Icons: Tabler. Uploads: Mantine Dropzone. It only shows what the backend returns:
no checking or cleaning logic lives here.

## Run it (Node 18+)

Start the backend first (see `../README.md`), then in a second terminal:
```
cd frontend
npm install
npm run dev              # http://localhost:5173
```
The Vite dev server forwards `/api/...` to the backend at `http://127.0.0.1:8000`, so no `.env` is needed.

Check types and build: `npm run build`

## Folders and files

```
frontend/
  index.html  package.json  vite.config.ts  tsconfig.json  postcss.config.cjs
  src/
    main.tsx                   starts React: theme, fonts (Sora, JetBrains Mono), notifications
    App.tsx                    layout: icon rail + top bar (+ step tracker) + page; STEP_PAGES lists the pages
    theme.ts                   "Rose Plum" colours (COLORS) - change a theme here only
    styles.css                 page background, card shadow, table header style
    utils.ts                   formatBytes, formatDate, labelOf, copyText
    api/
      types.ts                 TypeScript copies of the backend models (backend/app/models/)
      client.ts                ALL backend calls: one function per API, numbered like routes.py
    hooks/
      useRoute.ts              which page is open, from the address bar (#/job/<id>/step/<n>)
      useJob.ts                loads the job (API 3); refresh() after every action
      recentJobs.ts            recent jobs kept in this browser (the backend has no "list jobs")
    components/
      IconRail.tsx             dark rail on the left: All jobs, open job, API docs
      TopBar.tsx               app name + study of the open job
      StepTracker.tsx          the 6 steps across the top with status; locked until Next was clicked on the step before
      StepLayout.tsx           frame of every step page: header card, stale notice, fixed Back/Next bar (Next / Finish job marks the step done)
      ActionCard.tsx           big "Create / Generate" card, shown ONLY while a step still has to be run
      StatTile.tsx             row of big-number tiles
      StatusBadge.tsx          Not started / Done / Out of date
      PlaceholderBadge.tsx     shown ONLY when a result has placeholder: true
      StaleNotice.tsx          "This step is out of date"
      ErrorNotice.tsx          backend error; for a 409 a "Go to Step n" button
      FileCard.tsx             drag-and-drop upload card: progress bar, summary, warnings
      CodeBox.tsx              dark JSON / R viewer with Copy and Download (Steps 3, 4, 6)
      InstructionsBox.tsx      optional LLM instructions with Save (Steps 4, 6)
      DownloadButton.tsx       one download button that shows the backend's error (Steps 5, 6)
    pages/
      StartPage.tsx            new job, recent jobs with progress, delete
      Step1Upload.tsx          step 1: 4 drag-and-drop cards
      Step2Questions.tsx       step 2: tiles + questions table with search and filters
      QuestionEditor.tsx       step 2: side panel to change type, variables, base (API 11)
      Step3Json.tsx            step 3: create JSON, tiles, warnings, both files
      Step4Validation.tsx      step 4: instructions, generate validation.R, unclear list, script
      Step5Ambiguities.tsx     step 5: the ambiguity list and its Excel download
      Step6Cleaning.tsx        step 6: instructions, generate, 3 downloads, changes, cleaning.R
```

## Rules for every screen
* Every value comes from an API. A screen never works anything out itself.
* After an action, call `refresh()` so the step list shows the backend's statuses.
* Show the `Placeholder` badge from the `placeholder` flag only (`<PlaceholderBadge placeholder={result.placeholder} />`).
* A step is only marked done (check mark) when the user clicks **Next** on it (API 27). Until then it shows "Ready: click Next".
* A step that still has to be run shows an `ActionCard`; once done, only a small "Rebuild" in the header.
* Show errors with `<ErrorNotice error={e} goToStep={goToStep} />`. A 409 gets a "Go to Step n" button by itself.
* Downloads use `api.download...()`: it shows the backend's error instead of saving an error page.

## Adding a screen
1. Create `src/pages/StepNName.tsx` taking `StepPageProps` and wrapping its content in `<StepLayout>`.
2. Add it to `STEP_PAGES` in `App.tsx`.
3. Call the backend only through `api` in `src/api/client.ts`.
