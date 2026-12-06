# Bandwise: what was built and how

**Date:** 2 December 2026
**Status:** working first version (v0.1.0), running locally, tested end to end
**Related documents:** `IMPLEMENTATION_PLAN.md` (original plan), `TECH_PLAN_AND_FEASIBILITY.md` (technical plan), `README.md` (how to install and run)

This document records what has been implemented, how each part works, how it was verified, and what is still missing.

---

## 1. Summary

Bandwise is a local web app for preparing for the TOEFL iBT format introduced on 21 January 2026. It runs entirely on your computer: a small Python service stores everything in a local database and serves a React website in your browser. There is no login or signup, and nothing is sent to the internet.

| Area | Status |
| --- | --- |
| All 12 task types (Reading, Listening, Writing, Speaking) | Done |
| Practice mode (untimed, explained straight away) and Test mode (timed) | Done |
| Timed section tests for each of the four sections | Done |
| Adaptive starting diagnostic (8 parts, about 36 minutes) | Done |
| Answer review with evidence, transcripts, recordings and samples | Done |
| Self-marking of writing and speaking with rubrics | Done |
| Dashboard, recommendations, streak, readiness evidence | Done |
| Learning content (3 handbook guides + 12 task guides) | Done |
| Offline audio for listening and speaking (Windows voices) | Done |
| Onboarding, settings, data export and reset | Done |
| One-click setup and start scripts (Windows) | Done |
| Backend tests (25) and browser end-to-end test | Passing |
| Full-length mock tests | **Not yet** (needs more content) |
| Pilot-size question bank (~240 sets) | **Not yet** (38 sets now) |
| AI marking of writing, speech recognition for speaking | **Not yet** (self-marking used instead) |
| Human editorial review of the questions | **Not yet** |

---

## 2. How to run it

1. Install the prerequisites (once):
   - `winget install --id=astral-sh.uv -e` (Python manager)
   - `winget install OpenJS.NodeJS.LTS` (Node.js)
2. Double-click **`setup.bat`**. It installs dependencies, builds the website, checks all content and renders the audio.
3. Double-click **`start.bat`**. The app opens at <http://127.0.0.1:8765>.

For development, **`dev.bat`** runs the API with auto-reload on port 8765 and the website with hot reload on <http://localhost:5173>.

---

## 3. Architecture

```
┌──────────────────────────── Your computer ─────────────────────────────┐
│                                                                        │
│  Browser (React app)                 Local service (Python, FastAPI)   │
│  http://127.0.0.1:8765               listens only on 127.0.0.1:8765    │
│  ┌──────────────────────┐  /api/*   ┌──────────────────────────────┐   │
│  │ Pages, task screens, │ ────────► │ Security check (local only)  │   │
│  │ recorder, timers,    │ ◄──────── │ Sessions, marking, progress  │   │
│  │ review, self-marking │   JSON    │ Serves the built website too │   │
│  └──────────────────────┘           └──────────────┬───────────────┘   │
│                                                    │                   │
│        ┌───────────────────────────────────────────┼───────────────┐   │
│        ▼                        ▼                  ▼               ▼   │
│  content/ (read-only)    data/bandwise.db    data/recordings/   audio  │
│  profile, packs, forms,  (SQLite: sessions,  (your speaking     (.wav  │
│  rubrics, guides         answers, grades)    answers)           files) │
└────────────────────────────────────────────────────────────────────────┘
```

**Key idea:** content (questions, rubrics, guides) is kept as JSON and Markdown files in `content/`. On startup the service checks it and imports it into the database. Your learning data (sessions, answers, marks, recordings) lives only in `data/`, which is excluded from Git.

### Technology used

| Layer | Technology | Why |
| --- | --- | --- |
| Backend | Python 3.12, FastAPI, Pydantic v2, Uvicorn | Simple, typed, fast to build; strong validation of content |
| Database | SQLite (built into Python) in WAL mode | No server to install; safe concurrent reads and writes |
| Python tooling | uv | One command installs Python and all dependencies |
| Frontend | React 19, TypeScript, Vite 8 | Modern, fast builds, type-safe |
| Styling | Tailwind CSS 4 with custom design tokens | Consistent, professional look; easy to rebrand |
| Data fetching | TanStack Query | Caching, loading and error states handled in one place |
| Routing | React Router 7 | Page navigation in the browser |
| Icons and font | lucide-react, Inter (bundled, works offline) | Clean, commercial-quality look |
| Lessons | react-markdown + remark-gfm | Guides are written in plain Markdown |
| Audio | Windows built-in voices (System.Speech) | Offline, free, no large AI models needed |

---

## 4. Backend: what was built and how

All backend code is in `services/local_api/app/`.

### 4.1 Configuration (`config.py`)

- App name, version, and the exam profile ID (`2026-01-21`).
- Folder locations (`content/`, `data/`, the built website). Each can be overridden with an environment variable (`BANDWISE_CONTENT_DIR`, `BANDWISE_DATA_DIR`, `BANDWISE_WEB_DIST`), which the tests use to keep their data separate.
- Security settings: allowed host names (`127.0.0.1`, `localhost`) and the maximum recording size (15 MB).

### 4.2 Database (`db.py`)

**How it works:**
- SQLite with **WAL mode** (safe reads during writes), foreign keys on, and a busy timeout.
- Every change runs inside a `BEGIN IMMEDIATE` transaction through a `tx()` helper, so a request either fully succeeds or changes nothing.
- A versioned list of **migrations** creates and upgrades the schema. A `schema_version` table records which ones have run, so future versions can upgrade existing users' databases safely.

**Tables:**

| Table | Holds |
| --- | --- |
| `meta` | Settings (name, goal band, exam date, onboarding done) |
| `content_pack` | Imported content packs, version and checksum |
| `task_group` | Every question set (by ID and revision), its task, level, whether it is reserved for tests, and the full JSON |
| `session` | A practice drill, section test or diagnostic: mode, status, current part |
| `session_part` | Each part of a session: time limit, saved deadline, question sets, adaptive route, result |
| `response` | Your answer to each question, with a request ID and sequence number |
| `recording` | Your speaking recordings (file path, format, length) |
| `exposure` | Which question sets you have seen, and whether it was the first time |
| `grade` | Automatic marks and self-marks for each question |

### 4.3 Exam profile (`content/profiles/2026-01-21/profile.json`, `profile.py`)

One file describes the test format, so changes by ETS can be handled by editing data rather than code. It contains:
- The four sections (maximum questions and minutes, adaptive or not).
- The 12 tasks: name, short description, skills, how many sets one drill uses, and **timing rules** (seconds per set, per question, or per speaking item).
- The blocks for each timed section test.
- The **routing threshold** for adaptive modules (0.6 = 60% correct to reach the harder module; this is our simulator's choice, not an ETS figure).
- The ETS sources used and the date they were checked.

### 4.4 Content system (`content.py`)

**What it does:** loads, checks and serves all question sets.

**How it works:**

1. **Typed schema.** Each task family has a Pydantic model (Complete the Words, Reading, Listening, Build a Sentence, Email, Discussion, Listen and Repeat, Interview). A malformed file is rejected with a clear message.
2. **Editorial checks** (`check_group`) go beyond the schema and catch content mistakes:
   - Complete the Words: 5–12 blanks, first sentence left intact, one explanation per blank.
   - Multiple choice: at least 3 unique options, the answer is one of them, and **every evidence quote must actually appear in the text or transcript**.
   - Build a Sentence: 3–8 word groups, and every accepted order uses each group exactly once.
   - Email: 2–4 requirements. Discussion: at least 2 student posts. Writing samples at 2 or more levels.
   - Listen and Repeat: 4–7 sentences with 8–12-second windows. Interview: 2–4 questions of 45 seconds; samples must point to real questions.
3. **Pack loading.** Each pack has a `manifest.json` listing its files. The folder name must match the pack ID, and a checksum detects changes.
4. **Whole-library checks** (`validate_everything`): no duplicate IDs across packs, every test form refers to existing sets of the right section, and adaptive parts have both easier and harder versions.
5. **Safe import** (`sync_content`): valid packs are imported in one transaction. **A pack with errors is skipped and keeps its previous version**, so a bad edit never breaks the app. Sets used by test forms are marked **reserved** so they never appear in practice drills.
6. **Two views of every set:**
   - **Public view** (sent during a test): only what you need to answer. No answer keys, explanations, evidence, transcripts or samples. Listening sends only the audio link; Build a Sentence sends the word groups shuffled (with a fixed seed, never in a correct order).
   - **Review view** (sent only after you submit): everything, including answers, explanations, evidence, transcript timings, model audio and the rubric.
7. **Timing.** The time allowed for a set is calculated from the profile's timing rules plus the actual audio length.

**Complete the Words format:** a blank is written in the text as `prefix[missing letters]`, for example `tem[perature]`. Alternative spellings use `|`, for example `neigh[borhoods|bourhoods]`.

### 4.5 Exam engine (`sessions.py`)

This is the heart of the app: it creates sessions, enforces time, marks answers and controls when reviews unlock.

**Creating sessions:**

| Kind | How it is built |
| --- | --- |
| Practice drill, Practice mode | One part per set, untimed. Feedback after each set. |
| Practice drill, Test mode | One timed part containing all sets; time = sum of the sets' allowances. |
| Section test | Timed parts following the profile's blocks for that section. |
| Diagnostic | Parts taken from the test form file, including adaptive Module 2 parts. |

**Choosing questions:** practice drills pick **sets you haven't seen first**, then the ones seen longest ago. Reserved (test-only) sets are never used.

**Timing that survives reloads:**
- When you press Start, the server saves a **deadline** for that part. The timer in the browser counts down to that deadline, adjusted for any difference between your computer's clock and the server's.
- If you leave, the timer keeps running. When you come back after the deadline (plus a 20-second grace), the part is **submitted automatically** with whatever was saved.
- Saves are accepted up to 3 seconds after the deadline, and recordings up to 20 seconds, to allow for network delay.

**Saving answers reliably:**
- Every save carries a **request ID** (so a repeated request isn't applied twice) and a **sequence number** (so an older save that arrives late can't overwrite a newer one).
- Answers can only be saved to the current, open part. Once a part is submitted, it is locked.

**Speaking recordings:** uploaded files are checked for type and size, written to a temporary file and then renamed into place (so a half-written file is never used), and stored in `data/recordings/<session>/`.

**Submitting a part:**
1. Can be called twice safely: the second call returns the same result.
2. Marks every objective question and records first exposure (was this the first time you saw the set?) and whether it was assisted (Practice mode).
3. **Adaptive routing:** after a Module 1 part, if you got at least 60% right, Module 2 becomes the **harder** version; otherwise the **easier** one. Its time limit is set to match.
4. Moves to the next part, or finishes the session.
5. In Practice mode, returns the full review of that part straight away.

**Review lock:** a Test-mode session's answers stay hidden until the whole session is finished. Practice-mode sessions show each part's answers as soon as it is submitted.

**Self-marking:** only after the part is submitted, only for writing and speaking, and the score must be within the rubric scale (0–5, or 0–2 for Listen and Repeat). Re-marking keeps a short history of earlier marks.

### 4.6 Marking (`marking.py`)

Objective marking is fully deterministic (marking version `objective-1`):

| Task | Rule |
| --- | --- |
| Complete the Words | Accepts **either the missing letters or the whole word**. Ignores capitals, spaces and stray punctuation. Accepts every listed alternative spelling. |
| Multiple choice | The chosen option must equal the answer key. |
| Build a Sentence | The order must exactly match **one of the accepted orders** (some sentences have more than one correct order). |
| Writing and Speaking | Not auto-marked; self-marked with a rubric. |

An unanswered question is marked wrong and flagged as "skipped".

### 4.7 Official score arithmetic (`scoring.py`)

- Used only by the score calculator for **official** results. Practice results are never converted into bands.
- Section bands must be 1–6 in half-band steps.
- **Overall band** = average of the four bands, rounded to the nearest half band, with quarter values rounding **up** (5.25 → 5.5, 5.125 → 5.0). It uses whole-number arithmetic in half-band units to avoid rounding errors: `((sum_of_half_units + 2) // 4) / 2`.
- CEFR labels: 6 = C2, 5–5.5 = C1, 4–4.5 = B2, 3–3.5 = B1, 2–2.5 = A2, 1–1.5 = A1.

### 4.8 Progress and recommendations (`progress.py`)

The dashboard is calculated from your grades and exposures:

- **Per task:** questions attempted, accuracy, **recent accuracy** (last 20 answers), first-attempt accuracy in Test mode, average self-mark, sessions, last practised, and how many unseen sets remain.
- **Per section:** accuracy, self-mark ratio, tasks tried.
- **Totals:** questions answered, accuracy, completed sessions, and a **daily streak** (consecutive days with practice).
- **Recommendations (top 3):**
  - Tasks you haven't tried come first, in test order.
  - Practised tasks are scored by weakness: `(1 − recent accuracy) × 80`, plus up to 14 points for days since you last practised, plus 4 if unseen sets remain.
  - Practised but unmarked writing/speaking tasks get a reminder to self-mark.
- **Readiness evidence:** diagnostic done, timed section tests per section, and full mocks completed (target 3).

### 4.9 API and security (`main.py`)

**Security (the service is for this computer only):**
- Listens only on `127.0.0.1`.
- Rejects requests whose `Host` is not `127.0.0.1` or `localhost`. This blocks DNS-rebinding attacks from websites.
- Every request that changes data must carry the header `X-Bandwise: 1` and must not come from a foreign origin. This blocks cross-site attacks from other websites open in your browser.
- File paths for audio and recordings are validated, so no file outside the allowed folders can be read.

**Endpoints:**

| Group | Endpoints |
| --- | --- |
| App | `GET /api/health`, `GET /api/bootstrap`, `GET/PUT /api/settings`, `GET /api/dashboard` |
| Library | `GET /api/lessons`, `GET /api/lessons/{slug}`, `GET /api/tests`, `GET /api/content/status`, `POST /api/content/reload`, `GET /api/media/{pack}/{file}.wav` |
| Sessions | `POST /api/sessions`, `GET /api/sessions`, `GET /api/sessions/{id}`, `POST …/parts/{n}/start`, `PUT …/responses`, `POST …/recordings`, `GET /api/recordings/{id}`, `POST …/parts/{n}/submit`, `GET …/review`, `POST …/self-marks`, `POST …/discard` |
| Scores and data | `POST /api/scores/overall`, `GET /api/data/export`, `POST /api/data/reset` (requires typing `RESET`; keeps your name, goal and exam date) |
| Website | Any other path serves the built React app |

On startup the service runs migrations, imports content, logs any skipped packs and removes leftover temporary recording files.

---

## 5. Content: what was created and how

### 5.1 Question sets

All questions are **original** and written to match the published 2026 task formats. They are AI-assisted drafts that pass every automatic check, and each records its origin in a `provenance` field.

| Task | Practice sets | Diagnostic sets (reserved) | Total |
| --- | --- | --- | --- |
| Complete the Words | 2 | 1 | 3 |
| Read in Daily Life | 2 | 1 | 3 |
| Read an Academic Passage | 2 | 2 | 4 |
| Listen and Choose a Response | 4 | 3 | 7 |
| Listen to a Conversation | 1 | 1 | 2 |
| Listen to an Announcement | 1 | 1 | 2 |
| Listen to an Academic Talk | 1 | 1 | 2 |
| Build a Sentence | 5 | 3 | 8 |
| Write an Email | 1 | 1 | 2 |
| Write for an Academic Discussion | 1 | 0 | 1 |
| Listen and Repeat | 1 | 1 | 2 |
| Take an Interview | 1 | 1 | 2 |
| **Total** | **22** | **16** | **38 sets, 107 scored questions** |

Every multiple-choice question includes an explanation, notes on tempting wrong options, the **evidence quote**, and the skill it tests. Every writing task and interview includes **sample answers at Level 5 and Level 3**, each with commentary.

Files:
- `content/packs/starter-practice/`: practice content (reading, listening, writing, speaking files).
- `content/packs/diagnostic-a/`: content used only by the diagnostic.

### 5.2 The starting diagnostic (`content/benchmarks/diagnostic-a.json`)

| Part | Content | Time |
| --- | --- | --- |
| Reading · Module 1 (routing) | Complete the Words (glaciers) + housing email | 5 min |
| Reading · Module 2 (adaptive) | Easier: "Why Bridges Have Gaps" / Harder: "Sleep and Memory" | 4.5 / 5 min |
| Listening · Module 1 (routing) | 3 Choose a Response + dining-hall announcement | 5 min |
| Listening · Module 2 (adaptive) | Easier: library conversation / Harder: bat echolocation talk | 4 / 5 min |
| Writing · Build a Sentence | 3 sentences | 2.5 min |
| Writing · Email | USB drive left in a borrowed laptop | 7 min |
| Speaking · Listen and Repeat | Campus open day, 5 sentences | 3 min |
| Speaking · Interview | Time management, 3 questions | 4 min |

### 5.3 Rubrics (`content/rubrics/`)

Four practice rubrics written in our own words: **Email**, **Academic Discussion** and **Interview** (0–5, each level with a label and description, guidance on how to judge, and a checklist of dimensions), and **Listen and Repeat** (0–2: Exact, Minor slips, Missed).

### 5.4 Learning guides

- `content/handbook/`: How the 2026 test works; Scores, bands and goals; How to get the most out of Bandwise.
- `content/lessons/`: one strategy guide per task, covering what you'll see, strategy steps, common traps, useful phrases where relevant, and a practice plan.

The app reads the title from the first `# ` heading and the summary from the first paragraph, so new guides appear automatically.

### 5.5 Audio (`scripts/generate_audio.py`, `scripts/tts_sapi.ps1`)

**How it works:**
1. The Python script collects every spoken line: each listening set becomes one clip; each Listen and Repeat sentence and each interview question becomes its own clip.
2. It writes a job list and calls a PowerShell script that uses the **Windows built-in voices** (Microsoft Zira = female, Microsoft David = male) to render each line as a WAV file (22 kHz, 16-bit mono).
3. Python joins the lines of a conversation with natural pauses (0.5–0.7 s depending on the task) and writes a **timing file** with the start and end of every line. The review screen uses this to highlight the transcript line being played and to replay any line on click.
4. Each clip stores a hash of its script. **Only clips whose script changed are re-rendered.**
5. If an audio file is missing, the browser reads the script with its own voice instead (development fallback).

Result: 32 clips (about 20 MB) rendered in about 3 seconds, fully offline.

---

## 6. Frontend: what was built and how

All frontend code is in `apps/web/src/`.

### 6.1 Design system

- **One colour per skill, used everywhere:** Reading = blue, Listening = violet, Writing = orange, Speaking = green. Main buttons are near-black (slate-900), and indigo is the accent colour.
- **Typography:** Inter variable font, bundled so it works offline; consistent sizes and spacing.
- **Components** (`components/ui.tsx`): buttons (7 styles, 3 sizes, loading state), cards, section badges and icons, pills, progress bars, modals (close with Escape), notices, stat cards, a segmented control, empty and error states, and the logo.
- **Branding in one place:** `src/brand.ts` holds the product name, tagline and the ETS trademark notice. Change it there to rebrand.
- **Layout:** a sidebar on desktop (navigation, a goal card with exam countdown, trademark notice) and a top bar with scrolling navigation on mobile.

### 6.2 Pages

| Page | What it does |
| --- | --- |
| **Welcome** (`/welcome`) | 4 steps: introduction and name, goal band and exam date, speaker and microphone check, then start the diagnostic or explore. Shown until onboarding is completed. |
| **Home** (`/`) | Greeting and exam countdown, "continue where you left off", diagnostic banner (hidden once started or done), top 3 recommendations, stats, skills overview, readiness steps, recent activity. |
| **Practice** (`/practice`) | Filter by skill; switch between Practice and Test mode; a card per task with accuracy, sessions and unseen sets; a link to the strategy guide; a timed section test per section. |
| **Learn** (`/learn`, `/learn/:slug`) | Handbook and task guides, rendered from Markdown, with "Practise this task" and "Timed attempt" buttons and a link to the next guide. |
| **Tests** (`/tests`) | The diagnostic with its outline, start/resume/see-results buttons, a notice about upcoming mocks, and the **overall score calculator**. |
| **History** (`/history`) | All sessions grouped by day, with filters (All, Practice, Tests, In progress). |
| **Review** (`/review/:id`) | Score summary, adaptive route taken, per-section and per-task results, a "What next?" suggestion or a "mark your responses" prompt, then every part with answers and explanations. |
| **Settings** (`/settings`) | Name, goal, exam date; audio check; export and reset data; installed content and review status. |
| **Session player** (`/session/:id`) | The full-screen exam screen (see 6.3). |

### 6.3 The session player (`pages/SessionPlayer.tsx`)

**Flow:**
1. Loads the session state. If the session is finished, it goes to the review page.
2. **Part intro** (Test mode): section icon, time, number of sets, format (adaptive or fixed), instructions, a warning that the timer keeps running, and the test outline. In Practice mode the next item opens automatically.
3. **Active part:** top bar with section colour, label, save status and timer; the task screen; a set navigator; a bottom bar with Back/Next, unanswered count and Submit.
4. **Submit:** a confirmation dialog warns about unanswered questions (and, in Test mode, that answers can't be changed). In Practice mode, feedback for that set appears straight away; in Test mode, the next part's intro appears, and the review opens at the end.

**How answer saving works (`useSaver`):**
- Choices save immediately; typing (blanks and essays) saves 0.7 seconds after you stop.
- Each save gets a unique request ID and an increasing sequence number based on time, so it stays correct across reloads.
- Failed saves retry with increasing delays (up to 8 seconds); the top bar shows "Saving…", "Saved" or "Retrying save…".
- Before submitting, all pending saves are flushed and awaited.
- If you close the tab while typing, pending saves are sent with `keepalive` so they still arrive.
- If the server says the part is closed (for example, time ran out), the screen refreshes to the correct state.

**How the timer works:** it counts down to the deadline saved on the server, corrected for clock difference. It turns amber under 1 minute and flashes red under 15 seconds. At zero, the part is submitted automatically.

**Exit:** "Save and leave" keeps everything; "Discard" abandons the session. In Test mode, a warning explains that the timer keeps running.

### 6.4 Task screens (`tasks/`)

| Screen | How it works |
| --- | --- |
| **Complete the Words** | The passage with the word's first letters in bold and an input sized to the number of missing letters; a side panel shows how many are filled. |
| **Reading** | Daily-life texts look like the real thing: notices, emails, and **chat bubbles** for group messages. Academic passages have numbered paragraphs in a scrollable panel beside the questions. |
| **Listening** | An audio player that plays **once in Test mode** (replay allowed in Practice mode). Questions appear only when the audio ends, and "played" is remembered across reloads. Practice mode has a "Show them now" link. |
| **Build a Sentence** | A chat layout: the speaker's line, then your reply built by clicking word groups into slots. Fully keyboard-operable: Tab and Enter to place, ← → to move, Enter to remove. |
| **Writing** | The scenario and requirements (email) or the professor's question and classmates' posts (discussion), beside an editor with a live word count. **Spell check is off**, as on test day. |
| **Speaking** | See below. |

**How the speaking screen works (`SpeakingTask.tsx`, `useRecorder.ts`):**
1. Intro card with a checklist (headphones, quiet room, timing rules) and a Start button.
2. For each item: the prompt plays → a **tone** → recording starts automatically, with a countdown ring and a live **voice-level meter** → "Done"/"Finish answer" stops early → the recording is **uploaded with up to 3 retries**.
3. Practice mode: after each item you can listen back, see the tip (interview), and **try again** or go next.
4. Test mode: items run back to back with no re-recording, like the real test.
5. After a reload it **resumes from the first item without a recording**.
6. Microphone problems (blocked, not found, in use) show a clear message and a "Try again" button.

The recorder uses one shared microphone stream with echo cancellation and noise suppression, and picks a format the browser supports (WebM/Opus, Ogg or MP4).

### 6.5 Review and self-marking (`review/`)

| Task | Review shows |
| --- | --- |
| Complete the Words | The passage with each answer in green (correct) or red (your answer crossed out, correct word shown), plus an explanation for every blank. |
| Reading | The text with **evidence highlighted**; for each question your answer, the correct answer, notes on wrong options, the explanation and the evidence quote. |
| Listening | A **clickable transcript** synced to the audio (the current line is highlighted; click a line to replay it), with evidence highlighted, plus the questions as above. |
| Build a Sentence | Your sentence against every accepted correct sentence, with the grammar explanation. |
| Writing | Your response and word count, the prompt, **sample answers** at each level (in tabs) with commentary, and the self-mark panel. |
| Speaking | For each item: the text, the model or question audio beside **your recording**, the tip, samples, and the self-mark panel. |

**Self-mark panel:**
- Short "how to judge" guidance.
- A checklist of what the response did.
- Rubric levels as selectable cards, from highest to lowest.
- An optional note.
- Save and Update buttons with a "Saved" confirmation.
- A reminder that self-marks are practice estimates, not official scores.

### 6.6 Accessibility and usability

- Visible focus rings; every input has a label; choices are real radio buttons.
- The save status is announced to screen readers (`aria-live`), and the timer has `role="timer"`.
- The sentence builder works fully from the keyboard.
- Clear empty, loading and error states with actions ("Try again", "Go home").
- Works on mobile and desktop.

---

## 7. Scripts

| File | What it does |
| --- | --- |
| `setup.bat` → `scripts/setup.ps1` | Checks uv and Node (with install instructions if missing), installs backend and frontend dependencies, builds the website, validates content and renders audio. |
| `start.bat` → `scripts/start.ps1` | If already running, just opens the browser. Otherwise builds if needed, starts the service on port 8765 and opens the browser once the service answers. Options: `-Port`, `-NoBrowser`. |
| `dev.bat` | API with auto-reload plus the Vite dev server with hot reload. |
| `scripts/validate_content.py` | Prints counts per task and every content problem; exit code 1 on errors. |
| `scripts/generate_audio.py` | Renders changed audio clips (`--force` re-renders all). |

---

## 8. How it was verified

### 8.1 Automated backend tests (`services/local_api/tests/`): 25 passing

Run with `cd services/local_api` then `uv run pytest -q`. Tests use a temporary data folder, so they never touch your data.

| Test | Checks |
| --- | --- |
| Overall band (7 cases) and invalid bands (3 cases) | ETS rounding rules, including 5.25 → 5.5 and 5.75 → 6.0 |
| CEFR labels | Band → level mapping |
| Cloze parsing and marking | Alternative spellings, full word or missing letters, capitals and spaces ignored |
| Sentence marking | Alternative correct orders accepted |
| All shipped content is valid | Every pack and form passes every check |
| Public view hides keys | No answers, explanations, evidence or samples in any public view |
| Health and bootstrap | 12 tasks, content loaded |
| Security | Writes without the header, from a foreign origin, or to a foreign host are refused |
| Practice drill flow | Answers saved, an older save can't overwrite a newer one, feedback shown, submit is repeatable, closed parts reject answers |
| Test-mode lock | Review is locked until the session is finished |
| **Adaptive routing** | All correct → harder Module 2; all wrong → easier Module 2 |
| Reserved content | Diagnostic sets never appear in practice |
| Self-marking | Locked before submit, out-of-range scores rejected, shown on the dashboard |
| Score endpoint | Returns 5.5 / C1 for the ETS example |

### 8.2 Content validation

`validate_content.py` reports: 2 packs, 38 sets, 107 scored questions, 16 reserved, **all content valid**.

### 8.3 Frontend checks

- TypeScript type check: no errors.
- Production build: succeeds (about 0.5 s).

### 8.4 End-to-end browser test

A Playwright script drove **Microsoft Edge (headless)** against the app started through the real `start.ps1`. It used an isolated data folder and a **simulated microphone**. It checked:
1. Onboarding (name, goal, exam date, sound check, explore).
2. Dashboard.
3. Practice drill (Read in Daily Life): answering, feedback, completing all sets, review page.
4. Test-mode Complete the Words: typing, saving, timer, discarding.
5. Build a Sentence.
6. Listening: playback and revealing questions.
7. **Listen and Repeat with a real recording upload.**
8. Email writing, then self-marking with a saved mark.
9. Starting the diagnostic: part intro, timer, Module 1.
10. Learn, guide, Tests, History, Settings, and the mobile layout.

**Result: every step passed, with no console errors or failed requests.**

This script is not yet part of the repository. It was run from a temporary folder during development.

### 8.5 Problems found during testing and how they were fixed

| Problem | Cause | Fix |
| --- | --- | --- |
| Screen went blank after submitting answers | Newer Edge/Chrome versions make `window.scrollTo()` return a Promise; a React effect returned it, and React tried to call it as a clean-up function | Wrapped the effect body in braces so it returns nothing |
| "Start diagnostic" button text invisible | Two text colours on the same button (white and dark); white won | Added a proper `light` button style |
| Diagnostic banner shown while a diagnostic was already in progress | Banner only checked for a finished diagnostic | Also hides it when one is in progress |
| Session subtitle repeated the title; timed drills said "Finish test" | Labels written for tests, reused for drills | Drill-specific labels ("Practice mode · …", "Finish") |
| Single-set drills showed "· 1 of 1" | Label always included the counter | Counter only shown when there is more than one set |
| "Auto-marked" chip wrapped onto two lines on long task names | Chip could shrink | Chips no longer wrap or shrink |

---

## 9. Your data and privacy

- Everything is stored in `data/` on your computer: the SQLite database and `data/recordings/`.
- Nothing is uploaded. The service only accepts requests from this computer.
- `data/` is excluded from Git, so personal data can't be committed by accident.
- **Settings → Export my data** downloads a JSON file of all your history. **Reset progress** deletes your history and recordings and keeps your name, goal and exam date.

---

## 10. What is not done yet

| Item | Why it matters | Suggested next step |
| --- | --- | --- |
| Human review of all questions | Content is AI-assisted; errors would harm trust and learning | Have a qualified English teacher or editor review every set, then change `review_state` to `reviewed` |
| Bigger question bank | 22 practice sets run out quickly | Grow to the pilot size (~240 sets, ~600 questions) and then the full release (~1,000 sets) |
| Full mock tests | Needed for real readiness evidence | Three full mocks are built (section 13); they open once every group has an approved review |
| Checked writing feedback and speech recognition | Self-marking depends on the learner's judgement | Done offline (section 13); test with real microphones and collect human marks before any automatic score |
| Better voices | Windows voices sound robotic | Add a neural voice engine (for example Kokoro) behind the same audio job format |
| Mac/Linux support | Scripts and audio are Windows-only | Cross-platform start script; a non-Windows voice engine |
| Product name | "Bandwise" is a placeholder | Check the trademark before launch; rename in `src/brand.ts` and `config.py` |
| Packaging | Users must install uv and Node | Build a desktop installer that bundles everything |
| Browser test in CI | `scripts/browser_smoke.mjs` passes in Edge locally | Run it in CI on a Windows runner |
| Source catalogue file | Planned in the technical plan, not created | Add `content/sources/catalog.json` if needed |
| Version control | Git is initialised, but nothing is committed | Make a first commit when you're ready |

---

## 11. How to extend it

**Add questions:** add sets to a pack's JSON files (or create a new pack folder with a `manifest.json`), run `validate_content.py`, then `generate_audio.py` for listening or speaking sets. Restart the app or use **Settings → Content → Reload**.

**Add a test form:** create a JSON file in `content/benchmarks/` like `diagnostic-a.json`. Sets used there become reserved automatically.

**Change the exam format:** edit `content/profiles/2026-01-21/profile.json` (timing, section tests, routing threshold), or add a new profile folder if ETS changes the test.

**Rebrand:** change `apps/web/src/brand.ts`, the logo in `components/ui.tsx` and `public/favicon.svg`, and `APP_NAME` in `services/local_api/app/config.py`. Colours are defined in `apps/web/src/index.css`.

---

## 12. File map

```
Toefl/
├── setup.bat, start.bat, dev.bat       One-click setup, start and development
├── README.md                           Install and usage guide
├── IMPLEMENTATION_PLAN.md              Original plan
├── TECH_PLAN_AND_FEASIBILITY.md        Technical plan and feasibility
├── IMPLEMENTATION_REPORT.md            This document
├── apps/web/                           Website (React + TypeScript + Tailwind)
│   └── src/
│       ├── main.tsx, App.tsx           Start-up and routes
│       ├── brand.ts                    Product name and legal line
│       ├── index.css                   Design tokens and lesson typography
│       ├── components/                 UI kit, layout, audio player, mic check, Markdown
│       ├── lib/                        API client, types, hooks, audio, recorder, formatting
│       ├── pages/                      Welcome, Dashboard, Practice, Learn, Tests, History,
│       │                               Review, Settings, SessionPlayer
│       ├── tasks/                      Cloze, Reading, Listening, BuildSentence, Writing, Speaking
│       └── review/                     ReviewGroup, SelfMark
├── services/local_api/                 Local service (Python + FastAPI + SQLite)
│   ├── app/                            config, db, profile, content, sessions, marking,
│   │                                   scoring, progress, main
│   └── tests/                          25 automated tests
├── content/
│   ├── profiles/2026-01-21/            Exam format description
│   ├── packs/starter-practice/         22 practice sets (+ rendered audio)
│   ├── packs/diagnostic-a/             16 diagnostic sets (+ rendered audio)
│   ├── benchmarks/diagnostic-a.json    Diagnostic test form
│   ├── rubrics/                        4 self-marking rubrics
│   ├── handbook/                       3 general guides
│   └── lessons/                        12 task strategy guides
├── scripts/                            setup, start, validation, audio rendering
└── data/                               Your database and recordings (created on first run; not in Git)
```

---

## 13. Update, 3 December 2026: the remaining-work pass

This pass worked through [REMAINING_WORK.md](REMAINING_WORK.md). Everything that did not need an outside person was done. That file lists what is left, and this section explains how the new parts work. No group was marked `reviewed`, because no independent review has happened.

### 13.1 Content bank and checks

| What | How |
| --- | --- |
| Subskill vocabulary | Each task's subskills (62 in all) are defined in the exam profile under `tasks.<task>.subskills`. `check_group` rejects unknown names. Existing packs were normalised, and the three changed groups had their revision bumped. |
| Review records | `GroupBase.reviews` holds `{reviewer, date, revision, decision, attempted_before_key, notes}`. `review_errors` rejects `review_state: "reviewed"` without an approved record for the current revision, and rejects records for a future revision. |
| Families and near-duplicates | `GroupBase.family` names a shared stimulus. `family_errors` gives every group an owner, either the form that reserves it or "practice". A family with more than one owner, at least one of them a form, is an error. Same-task stimuli from different owners with a word-trigram Jaccard overlap of 0.35 or more are errors too. |
| Inventory | `app/inventory.py` computes per-form, per-branch capacity, the practice pool after reservation, subskill coverage and the release gates. `scripts/validate_content.py` gained `--report`, `--target starter/pilot/public` and `--csv`. |
| Three full mocks | `content/packs/mock-a`, `mock-b` and `mock-c` (53 groups each) and `content/benchmarks/mock-*.json`. Every path has a routing module and both stage-2 branches for Reading and Listening, the fixed Writing and Speaking mixes, and local audio. Time limits come from `group_seconds`, rounded up to 30 s. Topics differ across all three mocks and from practice. |
| Practice extension | `content/packs/practice-skills` (13 groups) covers every subskill left without practice once the mocks reserved their groups. Its first version repeated a Mock A line, and the near-duplicate check caught it. |
| Lessons | Each `content/lessons/<task>.md` has a "Skills this task tests" section that uses the profile's labels, so the coverage report finds every subskill. |

The mocks and the practice pack were written as compact Python builders and emitted as ordinary pack JSON. **The JSON in `content/` is the source of truth**; edit it directly and bump `revision`.

### 13.2 Answer-key privacy and repeatability

- **Build a Sentence leak fixed.** Chunk ids were `c1..cn` in answer order, so a learner could read the answer from the page source. Each session now gets opaque tokens, `"w" + sha256(key:session:seed:group:item:chunk)[:12]`, and a per-session shuffle that never shows an accepted order. The server converts tokens back to chunk ids before storing and marking, and unknown tokens get 422. The key is a per-install secret in `data/token.key`, outside the database, so the JSON export cannot recreate tokens.
- **Recorded seeds drive every random choice.** `sessions.new_seed()` is stored on the session and seeds drill picks, section tests, the sentence generator and the sentence shuffles. Replaying a seed on the same history picks the same groups. The API does not accept a seed, because a seed chosen by the client would make the tokens predictable.

### 13.3 Local drafting with Ollama

`scripts/draft_content.py` logs every attempt to `data/draft-packs/attempts.jsonl`, and `scripts/draft_batch.py` runs all 12 task types and summarises the results by prompt version. Prompt v2 sends a stricter schema: evidence, distractor notes, explanations, ids, sample levels and seconds are required, and app-owned fields are removed. It also sends the smallest shipped group of the same task as a format example, plus the allowed subskills, and allows 420 s per draft. With `qwen3.5:4b`, acceptance rose from 3 of 20 attempts to 6 of 19, and timeouts fell from 2 to 0. Seven task types now have a staged draft, but a spot check found factual and coherence errors. Results and failure reasons are in REMAINING_WORK.md section 3. No draft was imported.

### 13.4 Speaking transcription

| What | How |
| --- | --- |
| Install | The `asr` extra (`faster-whisper`). `setup.ps1` runs `uv sync --extra asr` and falls back to the core install. `scripts/get_speech_model.py` downloads a model into `models/faster-whisper-<size>`. `start.ps1`, `dev.bat` and `launch_bundle.py` set `BANDWISE_WHISPER_MODEL_DIR` when they find one. |
| Decoding fix | faster-whisper 1.2.1 passes `metadata_errors=` to `av.open`, and PyAV 19 rejects it, so every request failed with 503. `coaching._decode` now decodes with PyAV (16 kHz mono float32) and passes the samples to `transcribe`. Decoding failures return 422 "record it again". |
| Fair comparison | `_spoken_tokens` keeps digits and folds number words ("twenty-five" → `25`) before the diff. |
| Evidence | `scripts/asr_check.py` renders speech with the Windows voices, derives noisy, hummed, quiet, fast, silent, short, truncated, random and empty clips and a WebM/Opus version, runs each through `coaching.speech`, and saves `data/asr-check/results.json`. |

### 13.5 Writing feedback

`coaching.writing` returns the old fields (`word_count`, `paragraph_count`, `checklist`, `notes`) plus `sentence_count` and `checks: [{label, found, quote, tip}]`. A sentence splitter that keeps character spans means every quote is an exact excerpt; it does not split after titles ("Ms. Ortiz") and splits after "p.m." only before a capital.

- **Email.** For each requirement, it picks the most likely sentence by content-word overlap plus action cues (a question for "Ask", "sorry" for "Apologize", and so on). When the requirement names no content, such as "Explain what happened", the scenario's words are used. It also checks the greeting against the recipient's title, the sign-off, and informal markers.
- **Discussion.** It checks for a stated position early, each classmate named, a reason (including "if … will"), a specific example and linking words.
- **Both.** It flags short length, sentences over 40 words, a lowercase "I", adjacent repeated words, and 12 or more words copied from the prompt.

`review/Coach.tsx` shows each check as Found or Not found, with the quote and a tip, and says that this is not a score.

### 13.6 Release and stress verification

| Check | Result |
| --- | --- |
| `scripts/stress_sessions.py` | 102 concurrent session requests across all 12 tasks: no 5xx, no repeats, no reserved groups in practice, p95 about 0.2 s. The unseen pool ran out with a clean 409, and 20 generated-drill requests used all 32 template groups before a clean 409. Seed replay was exact. |
| Release zip | Built without draft omission and with transcription dependencies (192 MB). It was extracted outside the repo and run from its own runtime; content, audio, drills and refusal of unreviewed mocks were verified. `get_speech_model.py` is included. |
| Browser | `node scripts/browser_smoke.mjs` passed in Microsoft Edge. |
| Backup and restore | Tested in pytest with a real recording upload; recording bytes match after restore. |
| Pack revisions | Tested: an earlier attempt keeps its revision, responses and grades; new sessions get the new revision. |
| Automated tests | 51 passing (`tests/test_mocks_and_review.py` is new), plus frontend type check and build. |

---

*TOEFL® and TOEFL iBT® are registered trademarks of ETS. This product is not endorsed or approved by ETS.*
