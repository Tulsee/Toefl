# TOEFL Study Platform: Feasibility, Tech Stack and Build Process

**Written and technically reviewed:** 2 December 2026

**Companion to:** [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md). Both plans describe the same offline TOEFL iBT study platform. This file defines the Windows implementation and the tests that establish feasibility.

---

## 1. Short answer

- **Can it be built?** Yes. The core platform is a single-user offline web app. Its initial study features require ordinary browser and database capabilities. Model-based grading and generation have separate performance and quality gates.
- **Can it run on this laptop?** The documented Windows hardware is a reasonable target for the local app. The saved 4B trial shows that a model can execute on CPU, with a slow and unreliable result on that example. Measure the browser, audio, and model paths before committing to any latency target (Section 4).
- **What kind of "website" is it?** A **local web app**. It runs on your own computer and you open it in your browser at `http://localhost:<port>`. It is not hosted on the internet, and it has no accounts and no cloud server. This is what the plan asks for.
- **Biggest challenge:** sourcing, authoring, recording, and reviewing the initial bank, including **1,024 reviewed groups, at least 2,200 scored interactions, and 12 reserved mocks**. Start with a four-skill slice, then a personal pilot. Use the quotas for the complete release.

---

## 2. Machine assessment

### Hardware (recorded in the original assessment on 2 Dec 2026)

| Item | Value | What it means |
|---|---|---|
| CPU | Intel i5-1135G7, 4 cores / 8 threads | Fine for the app. AI models run, but slowly. |
| RAM | 16 GB | Enough, if only **one** AI model runs at a time. |
| GPU | Intel Iris Xe (built-in, ~2 GB shared) | No NVIDIA GPU, so AI models run on the **CPU**. |
| Disk C: | 325 GB total, **59 GB free** | Ollama stores models here by default. |
| Disk D: | 150 GB total, **121 GB free** | Put the project, models and audio here. |
| OS | Windows 11 Pro | The plan's first target is Windows, so this fits. |

### Recorded software inventory

This revision confirmed that Node, npm, the Python launcher, uv, Git, and Ollama resolve in the shell. ffmpeg did not resolve on PATH. The versions and model list below are from the original assessment. Phase 0 records runtime and model versions again for reproducible benchmarks.

| Tool | Version | Used for |
|---|---|---|
| Node.js | v26.13.0 (via nvm4w) | Frontend build |
| npm | 11.20.0 | Frontend packages |
| Python | 3.13.5 (Anaconda), 3.12.10 (py launcher) | Backend |
| uv | 0.12.5 | Python environments and packages |
| Git | 2.51.0 | Version control |
| Docker | 29.1.3 | Not needed for this project (see Section 5.3) |
| Ollama | installed | Local AI models |
| Ollama models | `qwen3.5:4b`, `qwen3.5:0.8b`, `nomic-embed-text` | Marking/generation (4b), embeddings for duplicate detection |

### Software missing

| Tool | Why | Install |
|---|---|---|
| ffmpeg | Convert and normalize audio when an audio workflow needs it | Verify the selected package and record a pinned version. Install or bundle it in Phase 0 if the chosen workflow requires it. |
| pnpm *(optional)* | Faster frontend installs than npm | `npm install -g pnpm` |
| espeak-ng *(maybe)* | Some text-to-speech engines need it for unusual words | Install only if the chosen TTS engine asks for it |

---

## 3. Recommended setup changes before starting

1. **Put new model and media files on D: when possible.** Record the model location during Phase 0. If storage is tight, configure Ollama's model directory and validate it after restarting. The core app setup stays independent of a model migration.
2. **Use Python 3.12 for the backend.** Create and lock a project environment with uv, then confirm the selected audio packages have compatible Windows builds. Pin the frontend runtime and lockfile too.
3. **Check the audio conversion path.** Verify that the selected decoder reads browser recordings. Add ffmpeg when needed for packaging, normalization, or model input.
4. **Use Chrome or Edge** for development and testing. Probe supported recording formats with `MediaRecorder.isTypeSupported()`, confirm actual record/playback on Windows, and store the MIME type returned by the recorder. [MediaRecorder format detection](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder/isTypeSupported_static)

---

## 4. Local AI benchmark (measured)

### Method

The original document records a single trial. This revision preserves those results and does not treat the trial as a model quality benchmark. Your `qwen3.5:4b` model ran through the Ollama API on CPU, with thinking turned off and JSON output on. It received a short email-marking task.

**Task given to the model:** an email to a professor that must (1) explain an absence, (2) ask for a make-up, and (3) ask about the deadline. Score it 0–5 and give 3 evidence-based comments.

**Email that was marked:**

> Dear Professor Lee, I am writing because I missed the lab session last Tuesday since I was sick. I want to ask if I can make up the experiment. Also I need to know if the report deadline can be extended. Thank you for understanding. Best, Sam

### Results

| Measure | Result |
|---|---|
| Model load (first call) | 10.3 s |
| Reading the prompt | 130 tokens at **43 tokens/s** |
| Writing the answer | 105 tokens at **8 tokens/s** |
| Total time | 26.4 s |
| Score given | **1 / 5** |

**Model's comments and what was wrong with them:**

| Model said | Reality |
|---|---|
| "lacks … appropriate salutation or sign-off" | **False.** The email has "Dear Professor Lee" and "Best, Sam". |
| "missing specific details like the date of the missed lab" | **False.** It says "last Tuesday". |
| "'Since I was sick' used as a fragment" | **False.** It is a correct subordinate clause. |

The response contains a greeting, sign-off, and an absence time. The recorded output therefore contains clear evidence errors. A suggested practice mark of 3/5 was an informal judgment. Treat the example as a regression fixture for unsupported feedback and use independently human-marked responses for validation.

### Estimated time for real marking

A real marking prompt with rubric, task and two example answers is about **2,000 tokens**, and a useful feedback answer is about **400 tokens**.

- Reading: 2,000 ÷ 43 ≈ **46 s**
- Writing: 400 ÷ 8 ≈ **50 s**
- Plus about 10 s model load if the model is not already in memory
- **About 1.5–2 minutes per essay.** That's fine as a background job, but too slow to wait for on screen.

A 7–9B model may mark better but will run at roughly **half** this speed (about 3–4 minutes per essay) and use about 5–6 GB RAM. Test it before deciding (Phase 0).

### Not yet measured (do in Phase 0)

- faster-whisper speed for a 45-second interview answer and a 10-second repeat answer
- Text-to-speech speed and voice quality for a 2–3 minute academic talk
- Mic recording → upload → transcription end to end in the browser

---

## 5. Recommended tech stack

### 5.1 Overview

One FastAPI process serves the built web pages and API. Keep learner data on local disk. Ollama runs as a separate local process when a model adapter is enabled.

```text
 Browser (Chrome/Edge)  ──http://localhost──►  FastAPI process (Python)
   React + TypeScript UI                        ├─ Exam engine (forms, routing, timers)
   - player, timers, recorder                   ├─ Marking (objective + rubric)
   - lessons, review, dashboard                 ├─ Content packs (import / validate)
                                                ├─ Job worker (one AI task at a time)
                                                │    ├─ Ollama (LLM)       → feedback, drafts
                                                │    ├─ faster-whisper     → speech-to-text
                                                │    └─ Kokoro / Piper     → text-to-speech
                                                ├─ SQLite (learner data, content index, search)
                                                └─ Files on disk (audio, recordings, packs)
```

### 5.2 Choices and reasons

| Layer | Choice | Why |
|---|---|---|
| Frontend framework | **React + TypeScript + Vite** | Matches the plan; you already use React + Vite in `ai_project`. |
| Routing / data fetching | React Router, TanStack Query | Standard, well documented, handles loading and retry states. |
| Styling | Tailwind CSS (or plain CSS modules) | Fast to build readable, responsive layouts. |
| Sentence tiles (Build a Sentence) | **dnd-kit** | Drag-and-drop with built-in **keyboard** support, which the plan requires. |
| Lessons | Markdown + react-markdown | The plan stores lessons as Markdown. |
| Mic recording | Browser **MediaRecorder** API | Built into the browser, records Opus/WebM, no plugin needed. |
| Audio playback | HTML `<audio>` + Web Audio API | Supports replay limits and the timing the exam rules need. |
| Backend | **Python 3.12 + FastAPI + uvicorn** | Matches the plan; the AI and audio libraries are in Python. |
| Python tooling | **uv** | Already installed; fast and reproducible environments. |
| Database | **SQLite** in WAL mode | One file, no server, safe enough for one user. |
| Search | SQLite **FTS5** | Built into SQLite; searches lessons, glossary and vocabulary offline. |
| Database access | SQLAlchemy 2 (or SQLModel) + **Alembic** migrations | Schema changes without losing learner history. |
| Content formats | **Pydantic** models → exported **JSON Schema** | One definition validates the API *and* the content pack files. |
| Background jobs | A **jobs table in SQLite + one worker thread** | Keeps AI work off the request path; no extra services. |
| Local LLM | **Ollama** with JSON Schema structured output | Request a schema-constrained response, then validate it on the server. Schema validity says nothing about the correctness of the feedback. [Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs) |
| Speech-to-text | **faster-whisper** (int8 on CPU), word timestamps | Fast on CPU and gives time-aligned words for Listen and Repeat. |
| Text-to-speech | **Kokoro-82M** (several natural voices); **Piper** as a lighter backup | Runs on CPU; used ahead of time to make listening audio. Check each voice's licence. |
| Audio tools | ffmpeg (+ PyAV, which faster-whisper uses) | Convert, trim and normalize loudness. |
| Duplicate detection | **rapidfuzz** (text similarity) + **nomic-embed-text** embeddings | Catches exact and near-duplicate questions; the embedding model is already installed. |
| Backend tests | **pytest** | Marking rules, routing, pack validation. |
| Frontend tests | **Vitest** + React Testing Library | Components and keyboard behaviour. |
| End-to-end tests | **Playwright** | Full exam flows: timers, reload, routing branches, mic denial. |
| Running the app | FastAPI serves the built React files; one **`start.bat`** | One command, one browser tab. |

### 5.3 What to leave out (and why)

| Not using | Reason |
|---|---|
| Docker | Uses RAM on a 16 GB laptop and adds nothing for a single local user. The mic runs in the browser anyway. |
| PostgreSQL / MySQL | SQLite is enough for one learner and is easier to back up (one file). |
| Redis / Celery | A SQLite job table and one worker thread is enough for one user. |
| Electron / Tauri desktop wrapper | Not needed at first; the browser works. Consider later for a one-click installer. |
| Cloud AI APIs at study time | The plan requires offline daily practice with no paid keys. |

---

### 5.4 Runtime and data contracts

Use two versioned boundaries. The content pack schema describes imported exam and learning assets. The local API describes the study session and what the browser can see at each stage. Generate TypeScript API types from FastAPI's OpenAPI output and check for drift in CI. Keep authored content, imported assets, and learner data in separate directories, with immutable content revisions referenced by saved attempts.

| Runtime use | First implementation |
| --- | --- |
| Start app | `setup.bat` calls a PowerShell setup script that checks pinned runtimes, builds the UI, applies migrations, and imports the starter pack. `start.bat` launches one app instance on loopback, waits for `/api/health`, then opens the browser. Report optional capabilities separately from core app health. |
| Browse and start | `GET /api/library` serves search and metadata. `POST /api/sessions` stores the form seed, profile, immutable group revisions, and both candidate branches for adaptive sections. The session view exposes only the current permitted stimuli and response controls. |
| Save and time | `PUT /api/sessions/{id}/responses/{itemId}` accepts a request ID and expected revision. Reject writes to finalized or expired parts and stale drafts. Store UTC deadlines when each timed part becomes active. On reload return the saved deadline and current state. |
| Route and finalize | `POST /api/sessions/{id}/sections/{part}/submit` marks objective answers, chooses and persists the adaptive branch where applicable, and advances the session in one transaction. Repeated requests return the saved result. Return a defined state if the deadline has already passed. |
| Capture and review | Upload a bounded audio file to the current response and verify it can be decoded. Use a staged file and deterministic storage ID so a retry can finish safely. Release persisted transcripts, answers and scoring guides through the review endpoint when the study mode allows it. |
| Queue model work | Use SQLite jobs with queued, leased, completed, failed, and cancelled states. Allow one model job at a time. Store an idempotency key, retry limit, and lease expiry. Recover interrupted jobs on startup without creating a second grade or published draft. |
| Back up and restore | Snapshot the SQLite database via the backup API and include the recording files referenced by that snapshot. Verify hashes and content-pack dependencies during restore, then activate the staged restore. Preserve recordings and retained packs when referenced by attempts. [SQLite backup API](https://www.sqlite.org/backup.html) |

Create migrations for `content_pack`, `task_group_revision`, `asset`, `form`, `session`, `response`, `recording`, `grade`, and `job` as those features land. Use stable revision references and unique constraints for one answer per session item and one job result per idempotency key. Use short SQLite transactions and bounded retries on busy writes. A session progresses from created to active to submitted or interrupted, with the timed part and grade status tracked separately. Capture the content revision and marking mode with every grade. [SQLite WAL behavior](https://www.sqlite.org/wal.html)

---

## 6. Feasibility by part

| Part | Runs on this laptop? | Notes |
|---|---|---|
| Exam engine: forms, timers, adaptive routing, saving | ✅ Yes | Normal web app logic. |
| Objective marking (choices, missing letters, sentence tiles) | ✅ Yes | Exact, rule-based, instant. |
| Mic recording and audio playback | ✅ Yes | Handled by the browser. |
| Dashboard, mistake log, review queue | ✅ Yes | Normal database queries. |
| Speech-to-text for Speaking | Pending local measurement | Test faster-whisper base and small on the target hardware; keep audio playback and rubric review available. |
| Text-to-speech for Listening audio | Pending local measurement | Benchmark Kokoro and Piper. Use prepared audio in sessions and generate new audio in background content jobs. |
| Writing feedback from local AI | ⚠️ Partly | ~1.5–2 min per essay and unreliable at 4B (Section 4). |
| Speaking content/grammar feedback | ⚠️ Partly | Built on the transcript, so it inherits the transcript's errors. |
| Automated pronunciation / intelligibility score | Deferred pending validation | Use audio playback and rubric self-marking in the pilot. A future audio-capable evaluator needs its own validation. |
| Generating new passages and lectures locally | ⚠️ Partly | 4B drafts need heavy editing to reach C1 level. |
| Duplicate detection | ✅ Yes | rapidfuzz + embeddings are light. |

---

## 7. Resource budget (estimates)

### Memory while studying

| Part | Approx. RAM |
|---|---|
| Windows + Chrome/Edge with the app open | 4–5 GB |
| FastAPI + SQLite | 0.2–0.4 GB |
| faster-whisper (small, int8) | ~1 GB while transcribing |
| Ollama 4B model | ~3–4 GB while loaded |
| Kokoro TTS | ~0.5–1 GB while generating |
| **Peak if one AI model runs at a time** | **~8–10 GB**, so it fits in 16 GB |

**Rule:** the job worker runs only **one** AI task at a time and unloads a model before loading a large one. Never load an 8B model, Whisper and TTS at the same time.

### Disk

| Item | Approx. size |
|---|---|
| Ollama models (4B now, maybe one 7–9B later) | 3–9 GB |
| Whisper model(s) | 0.2–1.5 GB |
| TTS model and voices | 0.3–1 GB (more if PyTorch is installed) |
| Python environment | 1–3 GB (PyTorch is the big one) |
| Frontend `node_modules` | ~0.5 GB |
| Listening/speaking audio (Opus at ~32 kbps ≈ 14 MB per hour) | Under 1 GB even for the full bank |
| Your own recordings | Small; grows slowly |
| **Total** | **About 10–20 GB.** Put it on D:. |

---

## 8. Important rules from the plan to keep in mind

These are easy to get wrong if they are not designed in from the start.

### Exam behaviour
- **Section order:** Reading → Listening → Writing → Speaking.
- **Adaptive sections:** Reading and Listening each have a routing module, then a lower or upper module. Pick **both** branch candidates when the form is created, then save the actual route **after** the routing module is scored.
- **The routing threshold is a simulator choice.** ETS does not publish it. Store it in the exam profile config and document it.
- **Timing:** Writing email 7 min, academic discussion 10 min. Listen and Repeat 8–12 s per prompt. Interview 45 s per answer. Store every limit in a **versioned exam profile** with its source and date.
- **Deadlines are saved on the server.** The UI counts down to the saved deadline, so reloading the page cannot reset the timer.
- **Answer keys never go to the browser during a test.** Send keys, transcripts and explanations only after submission.
- **Saving is idempotent.** Sending the same answer twice, or submitting late, must not create duplicates or corrupt results.

### Scores
- ETS reports sections and overall from **1 to 6 in half bands**.
- **Overall = mean of the 4 section bands, rounded to the nearest 0.5.** Example: 5.0, 5.5, 5.0, 5.5 → 5.25 → **5.5**.
- **Never** turn a percentage into a band, and never treat a 0–5 task mark as a 1–6 section score.
- Show **no numeric readiness prediction** until there is calibration evidence. Until then, show skill evidence and uncertainty.
- A readiness review needs **at least 3 recent, distinct, completed reserved mocks** covering all sections.

### AI marking safety
- The AI must return **structured JSON**: evidence quotes, notes per criterion, a 0–5 practice mark, and a confidence or review status.
- **Check that every quote really appears** in the learner's answer. Reject any result where it doesn't.
- If the AI fails, times out or is unsure, open **self-marking** with the rubric and example answers.
- Keep these three states separate: **blank answer**, **failed recording** and **unscored (technical problem)**.
- Save the model name, prompt version, rubric version and scoring version with every result.
- Pronunciation is never scored from a transcript alone.
- Release check from the plan: **≥85% within one point** and **mean absolute error ≤0.6**, measured on **50+ held-out human-marked answers per open task type** with two independent ratings and adjudication. Before passing, surface only validated non-numeric evidence and self-marking. Failed or unsupported feedback falls back to the rubric and examples.

### Data and security
- Learner answers and recordings stay **out of Git** and on the local disk. Provide export, import and delete.
- Protect the local API from other websites: check the `Origin` header and use a per-session token, so a random web page cannot call `localhost`.
- When importing packs, check archive paths and file types so a bad pack cannot write outside its folder.
- Write audio files atomically (temporary file, then rename) and clean up interrupted uploads.

### Content rights
- Author original exam questions, explanations, and sample responses. Adapt or bundle eligible supporting resources after asset-level review.
- **Never copy** ETS tests, paid question banks, recalled real exam questions or "dumps".
- Use [the multi-source catalog](IMPLEMENTATION_PLAN.md#internet-resource-catalog--reviewed-december-2-2026) to seed the registry. ETS and commercial tests serve as references. Open resources enter asset-level rights and editorial review before bundling.
- Track eligibility for automated authoring inputs and repo redistribution separately. Preserve compatible license notices, attribution and changes in each approved pack.

---

## 9. Build process

Phases 1–6 follow Section 9 of the implementation plan. Phase 0 is added to test the risky parts on this laptop first.

### Phase 0: Machine spikes (do first)
**Goal:** prove the risky parts work on this laptop before building on them.

- [ ] Record runtime versions, model names and digests, available disk and RAM, and supported browser formats. Set up a decoder and spare disk space for the audio tests.
- [ ] Small test page: record mic in the browser → upload → save → play back.
- [ ] Transcribe that recording with faster-whisper (try the `base` and `small` models). Record the time per 10 s and per 45 s of audio.
- [ ] Generate 2–3 minutes of speech with Kokoro and with Piper. Compare speed and how natural they sound. Check voice licences.
- [ ] Compare the installed 4B model with a larger CPU-compatible candidate if resources allow. Use 5–10 independently marked essays and known evidence errors as a screening set. Keep held-out release validation separate.
- [ ] Test audio playback formats (Opus/WebM, MP3) in Chrome and Edge.

**Done when:** the mic and bundled audio work, and the remaining trials record elapsed time, RAM and quality observations in this file. Model selection can continue alongside Phases 1–2. The core player and rubric self-marking can ship to the pilot with the models disabled.

### Phase 1: Repo and exam blueprint
- [ ] Create the folder structure (Section 10), `git init` and `.gitignore` (exclude learner data and models).
- [ ] Backend skeleton: FastAPI app, SQLite connection, Alembic, health endpoint.
- [ ] Frontend skeleton: Vite + React + TypeScript, routing, layout, API client.
- [ ] One process: FastAPI serves the built frontend; `start.bat` and `setup.bat` scripts.
- [ ] Pydantic models for: exam profile, task group, item, asset, content pack manifest. Export JSON Schema to `schemas/`.
- [ ] Write the **2026-01-21 exam profile**: section order, modules, all 12 task types, timings, routing rule, navigation and replay rules.
- [ ] Pack validator script: schema check, answer keys point to real options, asset files exist, checksums match.
- [ ] Seed `content/sources/catalog.json` from the 41 researched catalog entries. Use grouped rows as discovery leads and give each concrete artifact its own ID, profile evidence, access status and rights decisions. Register the four original pilot groups and their sources before import.

**Done when:** `setup.bat` and then `start.bat` open the app on a clean checkout, and the profile validates all 12 task types and both adaptive routes.

### Phase 2: Vertical slice (one group per section)
- [ ] Author **one group** for at least one task in each section (e.g., Read an Academic Passage, Listen to a Conversation, Write an Email, Take an Interview).
- [ ] Renderers for those tasks, with a shared player shell: timer, navigation, audio.
- [ ] Save answers (idempotent), drafts and recordings.
- [ ] Objective marking + review screen with evidence and explanations.
- [ ] Rubric screen + self-marking for writing and speaking.
- [ ] Add the queued transcription contract. Enable the local ASR adapter once Phase 0 verifies it. Keep playback and rubric self-marking available throughout.

**Done when:** you can read, listen, write and speak, close the app, reopen it and see all your work with feedback.

### Phase 3: Full curriculum
- [ ] Renderers for the remaining tasks (12 in total), each with guided and timed modes.
- [ ] Handbook, 12 task guides and skill lessons in Markdown, with FTS5 search.
- [ ] Glossary, vocabulary cards, mistake log and review queue.
- [ ] First-run mic/audio check and a short diagnostic covering all four skills.
- [ ] Content-writing templates and validators for every task type.

**Done when:** all 12 tasks work in guided and timed modes, and every subskill links to at least one lesson and one exercise.

### Phase 4: Section tests and mocks
- [ ] Seeded form builder (task, difficulty and topic slots; prefers unseen groups; excludes reserved and near-duplicate groups).
- [ ] Adaptive routing with saved branch choice.
- [ ] Server-saved deadlines; reload and interruption handling.
- [ ] Reserved mock inventory, kept separate from drills.
- [ ] Dashboard: what to practise next, which skills are improving, evidence toward 5.5.
- [ ] Playwright tests for both routes in both adaptive sections, timer expiry, reload and mic denial.

**Done when:** both adaptive routes pass replayable tests, and full mocks are stored separately from drills with item-level review.

### Phase 5: Content growth and local marking
- [ ] Grow the content bank (Section 11).
- [ ] Generate listening audio with the chosen TTS and review it by ear.
- [ ] Duplicate and near-duplicate detection (hashes + rapidfuzz + embeddings).
- [ ] AI writing feedback with JSON output and quote checking; self-marking fallback.
- [ ] Speaking: transcript + simple audio signals (silence, clipping, pause length).
- [ ] Implement the local generation queue for the complete release. Start with cloze and sentence templates, then add a local-model adapter for new passages, scripts, prompts and examples. Eligible drafts must pass automatic gates and be visibly labeled. Human review is required before a draft may enter the reviewed bank or a benchmark.
- [ ] Grader validation set (human-marked answers) if numeric AI marks are wanted.

**Done when:** the content targets are met and AI marking either passes its release check or clearly shows "hints only, self-mark".

### Phase 6: Offline release
- [ ] Package the offline app, approved content and media, pinned dependencies, and the selected local generation runtime and model assets where redistribution is permitted. Record checksums and startup requirements. Test the install bundle on a clean Windows environment.
- [ ] Test with the network off: complete a full mock, a review session and a generation job.
- [ ] Backup, export and restore of learner data; restart during marking and import.
- [ ] Install a new content pack over existing attempts without breaking history.

**Done when:** a clean Windows install can do the full study loop offline, through a full reviewed mock.

---

## 10. Folder structure

Same as the plan, with a few practical additions marked `← added`.

```text
README.md                     Quick start and how to use the platform
IMPLEMENTATION_PLAN.md
TECH_PLAN_AND_FEASIBILITY.md  This file                       ← added
start.bat / setup.bat         One-command setup and start      ← added
apps/web/                     React learner UI and author review queue
services/local_api/           FastAPI: exam engine, content, marking, jobs, storage
content/
  profiles/2026-01-21/        Exam profile and simulator rules
  handbook/                   In-app reference material
  lessons/                    Task guides and skill lessons (Markdown)
  rubrics/                    Original 0–5 descriptors and annotated anchors
  packs/                      Content packs: manifest, JSON, asset references
  sources/                    Source registry, licences, review dates
  benchmarks/                 Reserved mock forms
schemas/                      Exported JSON Schemas for packs and tasks
scripts/                      Setup, pack validation, audio generation, packaging
tests/                        pytest, Vitest, Playwright
data/                         Learner database, recordings (git-ignored) ← added
models/                       Downloaded model files (git-ignored)      ← added
```

---

## 11. Content strategy

### 11.1 Why content is the hardest part

The public release targets from the plan:

| Section | Groups |
|---|---|
| Reading | 60 Complete the Words, 60 Daily Life, 60 Academic Passages |
| Listening | 300 Choose a Response, 60 conversations, 50 announcements, 50 academic talks |
| Writing | 240 Build a Sentence, 36 emails, 36 academic discussions |
| Speaking | 36 repeat scenarios (7 sentences each), 36 interviews (4 questions each) |
| **Total** | **1,024 groups, 2,200+ scored questions, 12 reserved full mocks** |

Every group needs: the original text or script, questions, answer key, explanations, evidence spans or timestamps, and audio where needed. Every group must also be **checked by solving it before looking at the key**.

### 11.2 Who writes the content

| Source | Quality | Use for |
|---|---|---|
| Human authoring, with optional model assistance during development | Variable | Draft original lessons, passages, scripts, questions, keys, explanations and examples. Save drafts in staging with provenance and review state. |
| Rule-based templates | Exact | Complete the Words and Build a Sentence variants |
| Local 4B model (Ollama) | Low–medium | Optional "fresh draft" practice, clearly labelled, after automatic checks |
| You (human review) | Required | Solving each item, checking keys, listening to audio |

Study time stays offline with no API keys. The content pipeline supports human authoring and local tools. A cloud model is an optional development choice and receives only inputs cleared for that use. Drafts from every source go through the same publishing gates.

### 11.3 Content pipeline (per group)

1. **Plan:** pick the task, topic, difficulty and subskills.
2. **Draft:** text or script, questions, keys, explanations, evidence spans, and stable IDs for lines, options, blanks and transcript segments.
3. **Generate audio** (listening and speaking prompts) with the chosen TTS, using different voices for different speakers.
4. **Automatic checks:** schema, keys point to real options, evidence spans exist, audio files exist, checksums, duplicate check.
5. **Human review:** solve the item without the key, check for ambiguity, level, facts and audio clarity.
6. **Publish** into an immutable, versioned pack with a manifest and changelog.

### 11.4 Suggested smaller first targets (personal use)

If the app is first for your own study, start smaller and grow:

| Section | First target |
|---|---|
| Reading | 15 Complete the Words, 15 Daily Life, 15 Academic Passages |
| Listening | 60 Choose a Response, 15 conversations, 12 announcements, 12 talks |
| Writing | 60 Build a Sentence, 10 emails, 10 academic discussions |
| Speaking | 10 repeat scenarios, 10 interviews |
| Mocks | **3 reserved full mocks** (the minimum for a readiness review) |

### 11.5 From internet catalog to a shipped pack

1. **Seed the registry.** Transcribe the 41 catalog rows in the [implementation plan](IMPLEMENTATION_PLAN.md) into `content/sources/catalog.json`. Expand the rows into concrete artifacts with stable IDs. Record publisher, URL, artifact version, last checked date, section, exact task alignment, and availability. Mark vendor claims as claims until a maintainer checks the artifact against the current ETS profile.
2. **Choose an action per artifact.** Record separate decisions for reference use, use as a generation or adaptation input, and distribution. Keep restricted or uncertain artifacts in the catalog as URLs and original notes. Eligible assets move to staging with license evidence, attribution and checksums.
3. **Fill task coverage from multiple sources.** Use ETS for specifications, compare teaching and review approaches with independent providers, and use verified open or original material for local passages and explanations. Start with sources such as UNM writing OER for composition, NOAA and USGS for fact-checked topics, and original campus scripts for listening. Record the original author or approved source and any changes on each local group.
4. **Validate and publish.** Provide proposed CLI commands `catalog validate`, `pack validate`, `pack build`, `pack import`, and `bank coverage` through the same Python validation layer as the API. A manifest pins profile version, pack version, minimum app/schema version, group and asset checksums, and the required rights notices. Validate in staging. Activate a pack and its index in one transaction after moving verified files into content-addressed storage. Failed imports keep the active bank available.
5. **Keep it current.** Review the source catalog monthly and record format changes, broken links, and replacement editions. Maintain distinct publication, verification, and retirement dates. Publish changed study assets as new immutable pack revisions and keep old references for saved attempts.

### 11.6 Capacity, freshness, and scoring checks

- **Prove inventory before bulk authoring.** Run `bank coverage` as soon as mock templates exist. Report usable groups by task, stimulus family, route and reservation class. For each reserved form, count the routing module, lower module and upper module separately, plus the linear sections. Sum their unique group requirements across forms and add an explicit drill reserve. A personal pilot starts with the table in Section 11.4, but the three mock slots are available only once the capacity calculation passes. The same check governs the 12-mock release.
- **Keep set novelty measurable.** Version the template and duplicate checks. Store normalized text hashes and family IDs, use fuzzy similarity for near-duplicates, and evaluate embeddings only if they improve detection on labeled examples. Prefer unseen item and stimulus families during assembly. Report repeats honestly when a pool is exhausted and offer an approved generation or review path.
- **Make local generation incremental.** Ship validated rule-based generation for cloze and sentence building, then add schema-constrained local drafting for reading, listening, writing and speaking. For each new media prompt, draft the transcript first, render audio locally, check durations and transcript alignment, and keep an edit/review queue. Bound each job and preserve rejection reasons. Benchmarks draw only from reviewed groups.
- **Separate evidence from band estimates.** Objective marking and original rubrics work on the first slice. The grader consumes immutable submissions and validates evidence before display. Task-grade release validation measures the per-task rubric, while numeric 1–6 practice band estimates require separate external calibration evidence. Three reserved mocks supply progress evidence even while numeric band estimates are unavailable.

---

## 12. Risks and how to handle them

| Risk | Impact | Mitigation |
|---|---|---|
| Local AI marks wrongly (seen in Section 4) | Misleading feedback | Quote checking, JSON schema, hints-only until validated, self-marking always available |
| Local AI is slow | Long waits | Background job queue; show "marking…" and let the learner continue |
| Content volume is too large | Project stalls | Personal pilot targets, capacity checks, staged drafting and human review |
| TTS voices sound robotic | Listening practice is less realistic | Compare Kokoro and Piper in Phase 0; use several voices; review audio by ear |
| Whisper mishears accents or noisy audio | Wrong speaking feedback | Flag low-confidence segments; always allow playback and self-marking |
| RAM runs out | App freezes | One AI task at a time; unload models; keep an 8B model optional |
| C: drive fills up | Installs fail | Keep models and data on D: (`OLLAMA_MODELS`) |
| Exam format changes | Content becomes outdated | Versioned exam profiles; monthly check of ETS pages; a new profile for each change |
| Unapproved source assets enter a build | Offline packs cannot be distributed as intended | Artifact permissions in the catalog and pack manifest; reject assets with missing or incompatible rights |
| Answer keys leak into the test UI | Mocks become useless | Server sends keys only after submission; Playwright test for it |

---

## 13. Decisions to make

| Decision | Options | Suggested default |
|---|---|---|
| Personal pilot or complete release? | Small pilot / full content release | **Personal pilot first.** Record provenance and permissions from the first asset. Calibrate numeric automated grades before enabling them. |
| Local LLM size | 4B (fast, weak) / 7–9B (slower, maybe better) | Decide after the Phase 0 test |
| Text-to-speech engine | Kokoro (more natural) / Piper (lighter) | Decide after the Phase 0 test |
| Whisper model | base (faster) / small (more accurate) | Decide after the Phase 0 test |
| Content authoring | Human authoring with local or optional development tooling | **Human-reviewed original content.** Use templates for deterministic tasks and model drafts where they save editorial time. |
| Styling | Tailwind / CSS modules | Tailwind |
| Package manager | npm / pnpm | Either; npm is already installed |

---

## 14. Next steps

1. Scaffold the smallest working app with the locked toolchain, loopback launcher, one SQLite migration, and a health check. At the same time, test mic capture, playback and audio decoding on Windows.
2. Write and import four original groups, one per skill. Include a keyed reading passage, an audio conversation with evidence timestamps, a timed email, and a short interview with rubric review.
3. Demonstrate the whole loop offline. Start an attempt, save and reload mid-session, submit and mark, review the evidence, and verify that the result and recording survive a restart. Run the same flow with the model runtime disabled.
4. Expand to all 12 task types, then implement both adaptive paths and run the mock-capacity report before planning the next content batch.
5. Complete the personal pilot, expand the reviewed bank and reserved mocks to the release targets, and validate recording, generation, grading fallbacks, and backup/restore from a clean offline install.
