# Bandwise: TOEFL iBT (2026 format) preparation

A local web app for preparing for the TOEFL iBT format introduced on 21 January 2026. It covers all twelve task types, timed and adaptive tests, answer explanations, rubric-based self-marking for writing and speaking, and progress tracking. It runs entirely on your computer: no account, no internet needed after setup, and your data never leaves the machine.

> TOEFL® and TOEFL iBT® are registered trademarks of ETS. This product is not endorsed or approved by ETS. "Bandwise" is a working name; check trademark availability before any public launch.

## Quick start (Windows)

1. Install the two prerequisites (once):
   - **uv** (Python manager): `winget install --id=astral-sh.uv -e`
   - **Node.js LTS**: `winget install OpenJS.NodeJS.LTS`
2. Double-click **`setup.bat`**. It installs dependencies, builds the web app, checks the content and renders the audio with the built-in Windows voices (about a minute).
3. Double-click **`start.bat`**. The app opens at <http://127.0.0.1:8765>. Close the window or press Ctrl+C to stop.

For development, **`dev.bat`** runs the API with auto-reload and the web app with hot reload on <http://localhost:5173>.

## What's inside

| Area | Features |
| --- | --- |
| Onboarding | Name, goal band, exam date, speaker and microphone check, choice of diagnostic or free exploration |
| Practice | All 12 tasks in guided or timed mode, section tests, difficulty and subskill filters, and local sentence generation |
| Tests | Adaptive 8-part starting diagnostic (Reading/Listening routing → easier or harder Module 2); official overall-band calculator |
| Review | Highlighted evidence, option-by-option notes, time-aligned listening transcripts, model audio vs. your recording, level samples with commentary |
| Self-marking | Rubric levels, a checklist of what the response did, notes, history of re-marks |
| Progress | Accuracy by task and section, recent accuracy, streak, recommendations, readiness evidence (diagnostic, timed sections, mocks) |
| Learn | Searchable handbook and task guides, plus a searchable source catalog with offline summaries |
| Mistakes | Recent missed answers, supporting evidence, links to explanations, and fresh practice for the same subskill when available |
| Data | JSON history export, full backup and restore with recordings, and progress reset |

Design choices that matter for a commercial product:

- **No fake score predictions.** Practice results are reported as accuracy and self-marks, never as an estimated band.
- **Answer keys never reach the browser before submission.** The API sends a public view during a test and the full review only afterwards.
- **Server-side deadlines.** Timers survive reloads; an abandoned timed part is submitted automatically.
- **Saving that holds up.** Answers are idempotent and ordered, with debounced typing, retry and backoff, and a flush on submit and on tab close.
- **Accessibility.** Keyboard-operable sentence builder, labelled inputs, focus rings, `aria-live` save status, reduced visual noise.

## Project layout

```
apps/web/                 React 19 + Vite 8 + Tailwind 4 front end
  src/pages/              Dashboard, Practice, Learn, Tests, History, Review, Settings, Welcome, SessionPlayer
  src/tasks/              One renderer per task family (cloze, reading, listening, sentence, writing, speaking)
  src/review/             Review and self-marking components
  src/brand.ts            Product name and legal line (rebrand here)
services/local_api/       FastAPI + SQLite service (also serves the built web app)
  app/content.py          Content schema, editorial checks, public/review views
  app/sessions.py         Exam engine: sessions, deadlines, adaptive routing, marking, review
  app/progress.py         Dashboard and recommendations
  tests/                  pytest suite
content/
  profiles/2026-01-21/    Exam profile: sections, tasks, timing, routing threshold, ETS sources
  packs/starter-practice/ 22 practice sets across all 12 tasks
  packs/diagnostic-a/     16 reserved sets used only by the diagnostic
  benchmarks/             Test forms (diagnostic-a)
  rubrics/                Practice rubrics (email, discussion, interview, listen and repeat)
  handbook/, lessons/     Learning content (Markdown)
scripts/                  setup/start, content validation, offline audio rendering
data/                     Your local database and recordings (git-ignored)
```

## Useful commands

```powershell
# Back-end tests
cd services/local_api; uv run pytest -q

# Validate all content packs and forms
uv run --project services/local_api python scripts/validate_content.py

# Re-render audio after editing listening or speaking scripts (only changed clips are rebuilt)
uv run --project services/local_api python scripts/generate_audio.py

# Front-end type check and production build
cd apps/web; npm run typecheck; npm run build
```

## Adding content

Each content pack is a folder in `content/packs/<id>/` with a `manifest.json` and group files in JSON. On startup the service validates answer keys, evidence quotes, chunk orders, timing windows, and duplicate IDs. Increment a group's `revision` when you change it so old attempts retain their original questions and answers. An invalid update leaves the previously active groups in place. Run `validate_content.py` while writing content to see validation errors and counts for editorial review and missing distractor explanations.

The bundled questions are original **AI-assisted drafts** and are labelled as such in review. The short diagnostic uses drafts and helps choose what to study. A full mock requires every group in both possible adaptive branches to be marked as reviewed. Reviewers should solve each item independently, verify its key and distractors, and listen to its audio before marking it reviewed.

**Practice → Generate practice** builds up to five new indirect-question sentence exercises per request from a local template. The current template has 32 distinct subject and question combinations. Generated items remain draft practice, with their keys and explanations stored locally.

## Full backup and restore

Stop Bandwise before creating or restoring a backup. A full backup includes the SQLite database, saved question revisions, and recordings. Use a new archive name and restore into a new directory.

```powershell
uv run --project services/local_api python scripts/backup_data.py backup data data/bandwise-backup.zip
uv run --project services/local_api python scripts/backup_data.py restore data/bandwise-backup.zip data/recovered-data
$env:BANDWISE_DATA_DIR = (Resolve-Path data/recovered-data).Path
.\start.bat
```

Use trusted Bandwise backups. Keep the usual `data/` directory for your original local history.

## Roadmap

- Independently review the current bank, expand it to the pilot size, and build at least three full mocks
- Extend offline generation to additional task types and validate broader question quality
- Optional AI feedback on writing and speech recognition for speaking (local models), kept separate from self-marks
- Higher-quality neural voices (e.g. Kokoro) behind the existing audio job format
- Packaging as a desktop installer; accounts and sync only if needed for a hosted version
