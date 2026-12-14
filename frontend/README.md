# NORC DVC – frontend

Vite + React + TypeScript. The look is the client's mockup (`NORC-DVC-automation-mock-UI`):
its styles, Roboto font and logo are copied into `src/styles/norc.css` and `src/assets/` by
`tools/extract_mockup_assets.py`. No UI library. It only shows what the backend returns:
no checking or cleaning logic lives here.

## Run it (Node 18+)

Start the backend first (see `../README.md`), then in a second terminal:
```
cd frontend
npm install
npm run dev              # http://localhost:5173
```
The Vite dev server forwards `/api/...` to the backend at `http://127.0.0.1:8000`, so no `.env` is needed.

Addresses are clean (`/job/<id>/validation/files`, no `#`). The dev server already answers every address
with `index.html`; a production web server must do the same (send `index.html` for any path that is not
`/api/...` or a file), otherwise a reload on a study page shows "not found".

The UI is shown at 110% of the mockup's sizes: `html { zoom: 1.1; }` in `src/styles/app.css`.

Check types and build: `npm run build`

## How the screens are organised

```
Top bar:  logo · Data Validation & Cleaning · [Data validation] [Data cleaning] · (study menu)

Data validation:  Files → Mapping → Logic & R → Script
Data cleaning:    Files → Cleaning actions → Merge → Outputs → Script
```

| Tab | Backend | Its "Go to …" button |
|---|---|---|
| Validation · Files | upload, APIs 5-8 | marks step 1 done (API 27) |
| Mapping | questions, APIs 9-11 | marks step 2 done |
| Logic & R | edit a question (API 11), its lines of validation.R (API 17) | creates the JSON (API 12), marks step 3 done |
| Validation · Script | instructions (15), **Generate** (16), validation.R (17/18), still to check (19/20), JSON (14) | marks steps 4 and 5 done |
| Cleaning · Files | the validation report from R (API 28, optional) | ✓ kept in this browser |
| Cleaning actions | one action per problem of the report (API 29); without a report the default rules | ✓ kept in this browser |
| Merge / Outputs | **Coming soon** (no backend yet) | ✓ kept in this browser |
| Cleaning · Script | instructions (21), **Generate** (22), cleaning.R (23/24), report (25), cleaned data (26) | "Finish job" marks step 6 done |

## Folders and files

```
frontend/
  index.html  package.json  vite.config.ts  tsconfig.json
  src/
    main.tsx                 starts React, loads styles/norc.css and styles/app.css
    App.tsx                  top bar + the page for the address; a locked tab sends you to the last open tab
    progress.ts              the tabs of both sections, and when a tab is done (✓) or open
    utils.ts                 formatBytes, formatDate, copyText
    styles/
      norc.css               the mockup's styles (do not edit: made by tools/extract_mockup_assets.py)
      app.css                our few additions in the same look
    assets/                  norc-logo.png, fonts/roboto-*.woff2
    api/
      types.ts               TypeScript copies of the backend models (backend/app/models/)
      client.ts              ALL backend calls: one function per API, numbered like routes.py
    hooks/
      route.ts               the address: /  or  /job/<id>/<validation|cleaning>/<tab>[/<question>]
      useJob.ts              loads the job (API 3); refresh() after every action
      recentJobs.ts          recent studies kept in this browser (the backend has no "list jobs")
    components/
      TopBar.tsx             logo, section links, study menu
      AvatarMenu.tsx         round button: open study, New study, recent studies
      PageHead.tsx           study · job id, section title, one line of text (no Generate button here)
      Tabs.tsx               the tab row with counts and ✓; faded = locked
      GoButton.tsx           "Go to …" at the bottom right: the ONLY thing that marks a tab done
      FileLine.tsx           one upload row: Choose file / Replace, checks type and size, upload %
      CodeView.tsx           dark code box with line numbers, R colours, Copy and Download
      InstructionsCard.tsx   "Instructions for the AI" on both Script tabs
      Kpi.tsx                the row of number cards on the Script tabs
      Notice.tsx             coloured message box; ErrorNotice for API errors
      ComingSoon.tsx         tag for screens whose backend is not built yet
      SampleTag.tsx          "Sample result" when a result has placeholder: true
      Toast.tsx              short message at the bottom: showToast('Saved')
      Icon.tsx               the mockup's line icons
    pages/
      HomePage.tsx           start a study, recent studies (open / delete)
      SectionPage.tsx        page head + tabs + the open tab; TAB_PAGES lists which page shows which tab
      validation/            FilesTab, MappingTab, LogicTab, ScriptTab, questions.ts (shared helpers), index.tsx
      cleaning/              FilesTab, ActionsTab, MergeTab, OutputsTab, ScriptTab, index.tsx
```

## Rules for every screen
* Every value comes from an API. A screen never works anything out itself.
* After an action, call `refresh()` so the tabs show the backend's statuses.
* A tab gets its ✓ only from its own **Go to …** button (`GoButton`). The next tab stays locked until then.
* **Generate** buttons live only on the two **Script** tabs, under "Instructions for the AI".
* Show `<SampleTag placeholder={result.placeholder} />` next to results, so demo output is never mistaken for real.
* Mark anything without a backend yet with `<ComingSoon />`, and keep its controls disabled.
* Downloads use `api.download...()`: it shows the backend's error instead of saving an error page.

## Adding a tab
1. Create `src/pages/<section>/<Name>Tab.tsx` taking `TabPageProps` (`job`, `refresh`, `item`).
2. Add it to `TAB_PAGES` in `src/pages/<section>/index.tsx` and to the tab list in `src/progress.ts`.
3. End it with a `<GoButton>` that marks it done and opens the next tab.
4. Call the backend only through `api` in `src/api/client.ts`.
