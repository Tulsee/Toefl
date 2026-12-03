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
| Tests | Adaptive starting diagnostic, three full-length timed practice mocks, reviewed benchmarks when eligible, and official score history |
| Review | Highlighted evidence, option-by-option notes, time-aligned listening transcripts, model audio vs. your recording, level samples with commentary |
| Feedback | Rubric self-marking, task-aware writing checks that quote your own sentences, and optional local Speaking transcription |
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
  packs/pilot-extension/  4 more practice sets
  packs/practice-skills/  13 practice sets that cover every subskill outside the mocks
  packs/diagnostic-a/     16 reserved sets used only by the diagnostic
  packs/mock-a, -b, -c/   53 reserved sets each, used only by the three full mocks
  benchmarks/             Test forms (diagnostic-a, mock-a, mock-b, mock-c)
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
# ...with route capacity, the practice pool and subskill coverage, checked against a release gate
uv run --project services/local_api python scripts/validate_content.py --report --target pilot --csv data/inventory.csv

# Stress the service: 100+ concurrent sessions, unseen-pool exhaustion, generation, seed replay
uv run --project services/local_api python scripts/stress_sessions.py

# Re-render audio after editing listening or speaking scripts (only changed clips are rebuilt)
uv run --project services/local_api python scripts/generate_audio.py

# Front-end type check and production build
cd apps/web; npm run typecheck; npm run build
```

## Adding content

Each content pack is a folder in `content/packs/<id>/` with a `manifest.json` and group files in JSON. On startup the service validates answer keys, evidence quotes, chunk orders, timing windows, duplicate IDs and subskill names (each task's vocabulary is in the exam profile). Increment a group's `revision` when you change it so old attempts retain their original questions and answers. An invalid update leaves the previously active groups in place. Run `validate_content.py` while writing content to see validation errors and counts for editorial review and missing distractor explanations.

The bundled questions are original **AI-assisted drafts** and are labelled as such in review. The short diagnostic uses drafts and helps choose what to study. On **Tests**, the three full forms (`mock-a`, `mock-b`, `mock-c`) are available as timed practice. Benchmark eligibility requires an approved review for every group across both adaptive branches. If you open a form in practice, reserve a different form for a future benchmark. Reviewers should solve each item independently, verify its key and distractors, and listen to its audio. Record the decision on the group.

```json
"review_state": "reviewed",
"reviews": [{"reviewer": "A. Editor", "date": "2026-12-10", "revision": 1, "decision": "approved",
             "attempted_before_key": true, "notes": "Key and distractors verified; audio checked."}]
```

`reviewed` requires an approval for the current revision with `attempted_before_key: true`. Editing a group and bumping its revision sends it back for review. Audio rendering uses revision-specific filenames for new clips so earlier attempts can replay their own prompts. Existing clips can also be reused when their timing metadata matches the script. Groups can share a stimulus `family`. The validator rejects a family, or a near-duplicate stimulus (word-trigram overlap of 0.35 or more), that is split between a mock and practice or between two mocks.

**Practice → Generate practice** builds up to five new indirect-question sentence exercises per request from a local template. The current template has 32 distinct subject and question combinations. Generated items remain draft practice, with their keys and explanations stored locally.

### Drafting across all task types

Open **Practice → Draft new questions with a local model** to request and track one staged draft at a time. Set `BANDWISE_DRAFT_MODEL` before launching to use an installed local Ollama model other than the default. Staged packs stay under `draft-packs/` in the Bandwise data directory until reviewed and imported.

With Ollama running on this computer and a model already installed, run:

```powershell
uv run --project services/local_api python scripts/draft_content.py academic_talk water-study --topic "Managing urban rainwater" --level C1 --count 2
```

The command validates the schema, answer references, evidence and duplicate candidates, then stages accepted groups in `data/draft-packs/`. Every attempt is logged to `data/draft-packs/attempts.jsonl`. `scripts/draft_batch.py --run` drafts one group per task type and summarises acceptance and the most common rejection reasons; see REMAINING_WORK.md for the results with `qwen3.5:4b`. Review the text, keys, ambiguity and difficulty before copying the pack to `content/packs/`. For Listening and Speaking packs, run `scripts/generate_audio.py`, listen to each prompt, and check the timing files. Use `scripts/validate_content.py --target pilot` for the three-mock pilot gate, or `--target public` for the full release gates. [Ollama chat and structured output](https://docs.ollama.com/api/chat)

### Optional local transcription

Writing revision feedback runs without an AI model. `setup.bat` installs Faster Whisper (the service's `asr` extra; run `uv sync --project services/local_api --extra asr` if you sync by hand, since a plain `uv sync` removes it). Download a model once, which is the only online step:

```powershell
uv run --project services/local_api python scripts/get_speech_model.py   # models/faster-whisper-base.en
```

`start.bat`, `dev.bat` and the portable build use a model in `models/` automatically; `BANDWISE_WHISPER_MODEL_DIR` overrides it. In Speaking review, select **Transcribe recording locally**. Bandwise decodes the recording itself, opens the model from disk, flags uncertain segments and treats "fifteen" and "15" as the same word. A damaged or empty recording gets a clear message instead of a transcript. `scripts/asr_check.py` replays clean, fast, noisy, quiet, silent, very short and damaged clips through the same code. Transcripts and revision feedback leave rubric scores and official score history separate. [Faster Whisper](https://github.com/SYSTRAN/faster-whisper)

### Portable Windows build

Build the frontend and render the audio on the development machine, then run:

```powershell
uv run --project services/local_api python scripts/package_offline.py data/releases/Bandwise-Windows-x64.zip --include-transcription
```

Extract the zip and open **Start Bandwise.bat**. The portable build includes the Python runtime, pinned backend dependencies, built pages and practice audio. For a starter build only, `--omit-unrendered-drafts` can exclude unreserved drafts whose audio has yet to be rendered. The bundle records excluded IDs in `BUILD.json`. Model weights are set up separately. Run `node scripts/browser_smoke.mjs` with Microsoft Edge or set `BANDWISE_TEST_BROWSER` to another installed Chromium executable.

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

- Independently review the bank, starting with the three full mocks, so the pilot gate can pass
- Test transcription with real microphones and voices, and keep improving local drafting (most small-model drafts still need editing)
- Collect independent human ratings to validate any future automated task marks. A practice-to-official band estimate also needs an external calibration dataset.
- Higher-quality neural voices (e.g. Kokoro) behind the existing audio job format
- Packaging as a desktop installer; accounts and sync only if needed for a hosted version
