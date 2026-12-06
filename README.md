 data

<div align="center">

---

**Bandwise** is a study app for the TOEFL iBT format introduced on **21 January 2026**. It covers all twelve task types and runs adaptive, timed tests in the real section order. After you finish, it explains every answer with highlighted evidence, and it lets you mark your own writing and speaking against a rubric. It shows what to practise next.

It runs **entirely on your computer**. There's no account and no cloud, nothing is sent anywhere, and after setup it needs no internet connection.

> [!NOTE]
> TOEFL® and TOEFL iBT® are registered trademarks of ETS. This product is not endorsed or approved by ETS. "Bandwise" is a working name; check trademark availability before any public launch.

<a id="quick-start"></a>

## 🚀 Quick start

|    Step    | What to do                                                                                                                  | What happens                                                                                                                     |
| :---------: | --------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- |
| **1** | Install **uv** and **Node.js LTS** once:`winget install --id=astral-sh.uv -ewinget install OpenJS.NodeJS.LTS` | The two tools Bandwise is built with                                                                                             |
| **2** | Double-click **`setup.bat`**                                                                                        | Installs dependencies, builds the app, checks the content and records the audio with the Windows voices (about a minute)         |
| **3** | Double-click **`start.bat`**                                                                                        | Opens Bandwise at [http://127.0.0.1:8765](http://127.0.0.1:8765). Double-click **`stop.bat`** when you're done. |

> [!TIP]
> To transcribe your speaking answers on your own computer, run this once while online:
> `uv run --project services/local_api python scripts/get_speech_model.py`. This is the only download Bandwise needs after setup.

For development, **`dev.bat`** runs the API with auto-reload and the web app with hot reload on [http://localhost:5173](http://localhost:5173).

### Open Bandwise on your phone

1. Connect the laptop and phone to the same trusted Wi-Fi network.
2. Close Bandwise if it is already running, then double-click **`start-lan.bat`** on the laptop.
3. On the phone, open the address printed as **Open on your phone**, including `http://` and the port. Keep Bandwise running on the laptop.

To put Bandwise on your phone’s home screen, tap **Install Bandwise** on Bandwise Home. Use your browser’s install prompt if it appears. Over the Wi-Fi HTTP address, the button can show how to add a shortcut through the browser menu.

Both devices use the laptop’s study content and progress. Devices on the selected subnet can open the same profile while LAN mode is running. If the phone cannot connect, check that Windows Firewall allows inbound TCP on port 8765 for the local subnet and that the phone is on the main Wi-Fi network. The phone can read lessons and play available audio. Mobile browser microphone recording requires HTTPS.

To select a specific adapter, run `start-lan.bat -LanAddress 192.168.1.10` with the laptop’s IPv4 address. The usual **`start.bat`** starts in laptop-only mode.

**`stop.bat`** stops either mode, including when Bandwise is running in the background. If you started on a custom port, use that same port when stopping, for example `stop.bat -Port 8766`.

<a id="screenshots"></a>

## 🖼️ Screenshots

<p align="center">
  <img src="docs/screenshots/dashboard.png" alt="Home page with recommendations, accuracy, study streak and test readiness" width="100%">
  <br/>
  <sub><b>Home</b>: what to practise next, chosen from your accuracy, your self-marks and the tasks you haven't tried yet.</sub>
</p>

<table>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/screenshots/session.png" alt="A timed Academic Passage drill with the passage beside the questions">
      <br/><sub><b>Timed practice</b>: the passage sits beside the questions, and the timer keeps running if you reload.</sub>
    </td>
    <td width="50%" valign="top">
      <img src="docs/screenshots/review.png" alt="Review of a reading drill showing the learner's answer, the correct answer, explanations and highlighted evidence">
      <br/><sub><b>Review</b>: your answer, the correct one, why each option is right or wrong, and the evidence highlighted in the passage.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src="docs/screenshots/practice.png" alt="Practice page with every task grouped by section, with difficulty and subskill filters">
      <br/><sub><b>Practice</b>: every task, grouped by section, with difficulty and subskill filters and a practice or test mode.</sub>
    </td>
    <td width="50%" valign="top">
      <img src="docs/screenshots/tests.png" alt="Tests page with the adaptive diagnostic and full-length practice mocks">
      <br/><sub><b>Tests</b>: an adaptive starting diagnostic and three full-length mocks, each about 80 minutes.</sub>
    </td>
  </tr>
</table>

<p align="center"><sub>The screenshots show a demo learner's practice in a throwaway data folder.</sub></p>

<a id="the-test-at-a-glance"></a>

## 🧭 The test at a glance

|    | Section             | Tasks                                                                                                               | On test day | In Bandwise                                                                                                                   |
| :-: | ------------------- | ------------------------------------------------------------------------------------------------------------------- | :----------: | ----------------------------------------------------------------------------------------------------------------------------- |
| 🟦 | **Reading**   | Complete the Words · Read in Daily Life · Read an Academic Passage                                                | up to 30 min | Marked automatically, two-stage adaptive, evidence highlighted in review                                                      |
| 🟪 | **Listening** | Listen and Choose a Response · Listen to a Conversation · Listen to an Announcement · Listen to an Academic Talk | up to 29 min | Marked automatically and adaptive, with offline audio and transcripts synced to the audio                                     |
| 🟧 | **Writing**   | Build a Sentence · Write an Email · Write for an Academic Discussion                                              |    23 min    | Sentences marked automatically; emails and discussion posts marked by you against a rubric, with sample answers at each level |
| 🟩 | **Speaking**  | Listen and Repeat · Take an Interview                                                                              |    8 min    | Record in the browser, compare with model audio, mark yourself against a rubric, optionally transcribe offline                |

<a id="features"></a>

## ✨ Features

|      | Area                 | What you get                                                                                                                                                 |
| :--: | -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
|  👋  | **Onboarding** | Name, goal band, exam date, a speaker and microphone check, then the diagnostic or free exploration                                                          |
|  🎯  | **Practice**   | All 12 tasks in guided or timed mode, section tests, difficulty and subskill filters, and new sentence drills made on your computer                          |
| ⏱️ | **Tests**      | An adaptive starting diagnostic, three full-length timed mocks, and official score history                                                                   |
|  🔍  | **Review**     | Highlighted evidence, a note on every option, listening transcripts synced to the audio, model audio beside your recording, and sample answers with comments |
|  📝  | **Feedback**   | Rubric self-marking, experimental writing checks that quote your own sentences, and optional offline speaking transcription                                  |
|  📈  | **Progress**   | Accuracy by task and section, a study streak, recommendations, and readiness evidence from the diagnostic, timed sections and mocks                          |
|  📚  | **Learn**      | A searchable handbook, a guide for each task that names the skills it tests, and a source catalog that works offline                                         |
|  🔤  | **Vocabulary & Grammar** | 1,304 vocabulary entries across 24 themes, with definitions, example sentences and flashcards that track the words you know. The grammar book covers 71 topics with rules and common mistakes. The app also includes vocabulary and grammar drills. |
|  🔁  | **Mistakes**   | Recent wrong answers with their evidence and explanations, plus new practice for the same skill                                                              |
|  💾  | **Your data**  | JSON history export, full backup and restore including recordings, and progress reset                                                                        |

### Principles

- 🚫 **No made-up band scores.** Practice results show as accuracy and self-marks, never as an estimated band.
- 🔒 **Answers stay hidden until you finish.** The browser gets a question-only view during a test and the full review afterwards. Build a Sentence pieces get new hidden ids in every session, so the page source can't reveal the order.
- ⏳ **Deadlines live on the server.** Timers survive reloads, and an abandoned timed part is submitted automatically.
- 💽 **Answers save reliably.** Each answer is saved once, in order, with retries and backoff, and is saved again when you submit or close the tab.
- ♿ **Accessible.** The sentence builder works with the keyboard, inputs have labels, focus is visible, and save status is announced to screen readers.

<a id="how-it-works"></a>

## ⚙️ How it works

```mermaid
flowchart LR
  subgraph device["💻 Your computer: no account, no cloud"]
    direction LR
    UI["🖥️ Browser<br/>React 19 · Vite · Tailwind"]
    API["⚙️ Local service<br/>FastAPI · 127.0.0.1:8765"]
    DB[("🗄️ SQLite<br/>answers · recordings · history")]
    PACKS["📦 Content packs<br/>validated at start-up"]
    AUDIO["🔊 Audio<br/>recorded with Windows voices"]
    ASR["🎙️ Faster Whisper<br/>optional"]
    LLM["🤖 Ollama<br/>optional drafting"]
    UI <--> API
    API <--> DB
    PACKS --> API
    AUDIO --> API
    API -. "transcribe a recording" .-> ASR
    API -. "draft new questions" .-> LLM
  end
  style device fill:#f8fafc,stroke:#cbd5e1,color:#0f172a
  classDef core fill:#eef2ff,stroke:#6366f1,color:#1e1b4b
  classDef store fill:#f8fafc,stroke:#64748b,color:#0f172a
  classDef optional fill:#ecfdf5,stroke:#10b981,color:#064e3b,stroke-dasharray:4 3
  class UI,API core
  class DB,PACKS,AUDIO store
  class ASR,LLM optional
```

### A full mock, step by step

Reading and Listening are **two-stage adaptive**: your first module decides whether you get the lower or upper second module, as on the real test. Writing and Speaking use the full task mix.

```mermaid
flowchart LR
  subgraph R["Reading · about 27 min"]
    R1["Module 1"] --> RU["Upper module 2"]
    R1 --> RL["Lower module 2"]
  end
  subgraph L["Listening · about 22 min"]
    L1["Module 1"] --> LU["Upper module 2"]
    L1 --> LL["Lower module 2"]
  end
  subgraph W["Writing · 23 min"]
    W1["10 Build a Sentence<br/>1 email · 1 discussion"]
  end
  subgraph S["Speaking · about 6 min"]
    S1["7 Listen and Repeat<br/>4-question interview"]
  end
  RU --> L1
  RL --> L1
  LU --> W1
  LL --> W1
  W1 --> S1
  S1 --> REV["🔓 Review unlocks<br/>evidence · explanations · self-marking"]
  style R fill:#eff6ff,stroke:#3b82f6,color:#1e3a8a
  style L fill:#f5f3ff,stroke:#8b5cf6,color:#4c1d95
  style W fill:#fff7ed,stroke:#f97316,color:#7c2d12
  style S fill:#ecfdf5,stroke:#10b981,color:#064e3b
  classDef step fill:#ffffff,stroke:#cbd5e1,color:#0f172a
  classDef finish fill:#0f172a,stroke:#0f172a,color:#ffffff
  class R1,RU,RL,L1,LU,LL,W1,S1 step
  class REV finish
```

<a id="content-status"></a>

## 📦 Content status

| Pack                                   |     Sets     | Used for                                                                                 |
| -------------------------------------- | :-----------: | ---------------------------------------------------------------------------------------- |
| `starter-practice`                   |      22      | Practice across all 12 tasks                                                             |
| `pilot-extension`                    |       4       | More practice sets                                                                       |
| `practice-skills`                    |      13      | Practice for every skill that the mocks' own sets would otherwise leave without practice |
| `diagnostic-a`                       |      16      | The starting diagnostic only                                                             |
| `mock-a` · `mock-b` · `mock-c` |    53 each    | One full mock each, with both adaptive routes and different topics                       |
| **Total**                        | **214** | **557 scored questions** · 39 practice sets · 175 reserved for tests             |

> [!IMPORTANT]
> All questions are original **AI-assisted drafts**, and the app labels them as drafts. **None has had an independent review yet.**
> The three mocks pass every structural check, and you can take them now as **full practice mocks**. A mock counts toward readiness only when every set on both routes has an approved review. If you open a mock for practice, keep a different one unopened for a future benchmark.

<a id="for-developers"></a>

## 🛠️ For developers

<details>
<summary><b>Project layout</b></summary>

```
apps/web/                 React 19 + Vite 8 + Tailwind 4 front end
  src/pages/              Dashboard, Practice, Learn, Tests, History, Review, Settings, Welcome, SessionPlayer
  src/tasks/              One renderer per task family (cloze, reading, listening, sentence, writing, speaking)
  src/review/             Review, self-marking and writing/speaking feedback
  src/brand.ts            Product name and legal line (rebrand here)
services/local_api/       FastAPI + SQLite service (also serves the built web app)
  app/content.py          Content schema, editorial checks, review records, families, public/review views
  app/sessions.py         Exam engine: sessions, seeds, deadlines, adaptive routing, marking, review
  app/inventory.py        Route capacity, practice pool, subskill coverage and release gates
  app/coaching.py         Writing checks and local speech transcription
  app/progress.py         Dashboard and recommendations
  tests/                  pytest suite
content/
  profiles/2026-01-21/    Exam profile: sections, tasks, subskills, timing, routing threshold, ETS sources
  packs/                  Question packs (see Content status)
  benchmarks/             Test forms: diagnostic-a, mock-a, mock-b, mock-c
  rubrics/                Practice rubrics (email, discussion, interview, listen and repeat)
  handbook/, lessons/     Learning content (Markdown)
  study/                  Word list (vocabulary/) and grammar rule book (grammar/), in JSON
scripts/                  Setup/start, validation, audio, drafting, transcription checks, packaging, backup
docs/                     README banner and screenshots
data/                     Your local database and recordings (git-ignored)
```

</details>

<details>
<summary><b>Useful commands</b></summary>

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

# Browser smoke test (Microsoft Edge, or set BANDWISE_TEST_BROWSER to another Chromium)
node scripts/browser_smoke.mjs
```

</details>

<details>
<summary><b>Adding and reviewing content</b></summary>

Each content pack is a folder in `content/packs/<id>/` with a `manifest.json` and group files in JSON. On startup the service checks:

- answer keys and evidence quotes;
- the order of Build a Sentence pieces and timing windows;
- duplicate IDs;
- subskill names (each task's vocabulary is in the exam profile).

The word list and grammar rule book live in `content/study/`. Each vocabulary file is one topic list; each word needs a meaning and an example sentence that uses the word. Each grammar file is one category of topics, and each topic needs at least two rules and two common mistakes (wrong sentence, right sentence, why). A topic's optional `practice` names the drill its Practise button starts, and validation checks that the drill has content.

An invalid update leaves the previously active groups in place. Run `validate_content.py` while writing content to see errors, review counts and missing distractor explanations.

Increment a group's `revision` when you change it, so earlier attempts keep their original questions and answers.

Reviewers should solve each item before looking at the key, check the key and distractors, and listen to the audio. Then record the decision on the group:

```json
"review_state": "reviewed",
"reviews": [{"reviewer": "A. Editor", "date": "2026-12-10", "revision": 1, "decision": "approved",
             "attempted_before_key": true, "notes": "Key and distractors verified; audio checked."}]
```

The rules for review and duplicates:

- **Approval:** `reviewed` requires an approval for the current revision with `attempted_before_key: true`. Editing a group and bumping its revision sends it back for review.
- **Audio:** new clips get file names that include the revision, so earlier attempts can replay their own prompts. An existing clip is reused when its timing data matches the script.
- **Families:** groups can share a stimulus `family`. The validator rejects a family that is split between a mock and practice, or between two mocks.
- **Near-duplicates:** it also rejects a near-duplicate stimulus split the same way. A near-duplicate is one whose three-word sequences overlap by 35% or more.

**Practice → Generate practice** builds up to five new indirect-question sentence exercises per request from a local template with 32 distinct combinations. Generated items stay draft practice, and their keys stay on your computer.

</details>

<details>
<summary><b>Drafting questions with a local model (Ollama)</b></summary>

Open **Practice → Draft new questions with a local model** to request one draft at a time. When the job shows **Added to practice**, its questions are available in the practice bank as draft content. You can also find the pack under **Settings → Content**. Set `BANDWISE_DRAFT_MODEL` before launching to use an installed Ollama model other than the default.

From the command line, with Ollama running and a model installed:

```powershell
uv run --project services/local_api python scripts/draft_content.py academic_talk water-study --topic "Managing urban rainwater" --level C1 --count 2
```

The command validates the schema, answer references, evidence and possible duplicates, then stages accepted groups in `data/draft-packs/`. Every attempt is logged to `data/draft-packs/attempts.jsonl`. `scripts/draft_batch.py --run` drafts one group per task type and summarises how many were accepted and the most common reasons for rejection. [REMAINING_WORK.md](REMAINING_WORK.md) has the results with `qwen3.5:4b`.

Before copying a staged pack to `content/packs/`, review its text, keys, ambiguity and difficulty. For Listening and Speaking packs, run `scripts/generate_audio.py`, listen to each prompt and check the timing files. [Ollama chat and structured output](https://docs.ollama.com/api/chat)

</details>

<details>
<summary><b>Offline speaking transcription (Faster Whisper)</b></summary>

`setup.bat` installs Faster Whisper (the service's `asr` extra). If you sync by hand, run `uv sync --project services/local_api --extra asr`, because a plain `uv sync` removes it. Download a model once:

```powershell
uv run --project services/local_api python scripts/get_speech_model.py   # models/faster-whisper-base.en
```

`start.bat`, `dev.bat` and the portable build find a model in `models/` automatically; `BANDWISE_WHISPER_MODEL_DIR` overrides it. In Speaking review, select **Transcribe recording locally**. Bandwise:

- decodes the recording itself and opens the model from disk;
- flags uncertain segments;
- treats "fifteen" and "15" as the same word;
- gives a clear message for a damaged or empty recording instead of a transcript.

`scripts/asr_check.py` sends clean, fast, noisy, quiet, silent, very short and damaged clips through the same code. Transcripts never change rubric scores or official score history. [Faster Whisper](https://github.com/SYSTRAN/faster-whisper)

</details>

<details>
<summary><b>Portable Windows build</b></summary>

Build the frontend and render the audio on the development machine, then run:

```powershell
uv run --project services/local_api python scripts/package_offline.py data/releases/Bandwise-Windows-x64.zip --include-transcription
```

Extract the zip and open **Start Bandwise.bat**. The portable build includes the Python runtime, pinned backend dependencies, the built pages and the practice audio. Model weights are set up separately.

For a starter build only, `--omit-unrendered-drafts` leaves out unreserved drafts whose audio hasn't been rendered yet. `BUILD.json` lists any IDs left out.

</details>

<details>
<summary><b>Full backup and restore</b></summary>

Stop Bandwise before creating or restoring a backup. A full backup includes the SQLite database, saved question revisions and recordings. Use a new archive name, and restore into a new folder.

```powershell
uv run --project services/local_api python scripts/backup_data.py backup data data/bandwise-backup.zip
uv run --project services/local_api python scripts/backup_data.py restore data/bandwise-backup.zip data/recovered-data
$env:BANDWISE_DATA_DIR = (Resolve-Path data/recovered-data).Path
.\start.bat
```

Only restore backups made by Bandwise that you trust. Keep the usual `data/` folder for your original history.

</details>

### Documentation

| Document                                                    | What it covers                                     |
| ----------------------------------------------------------- | -------------------------------------------------- |
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)             | The product plan and release gates                 |
| [TECH_PLAN_AND_FEASIBILITY.md](TECH_PLAN_AND_FEASIBILITY.md) | Architecture and feasibility                       |
| [IMPLEMENTATION_REPORT.md](IMPLEMENTATION_REPORT.md)         | What has been built and how                        |
| [REMAINING_WORK.md](REMAINING_WORK.md)                       | What's left, especially the parts that need people |

<a id="roadmap"></a>

## 🗺️ Roadmap

- [X] All 12 task types with guided and timed practice, section tests and a mistakes queue
- [X] Adaptive starting diagnostic and three full-length mocks with both routes
- [X] Offline audio, offline speech transcription, and full backup and restore
- [X] Content checks: review records, stimulus families and near-duplicate detection
- [ ] **Independent review** of all 214 sets, starting with the 159 mock sets
- [ ] Transcription tests with real microphones and voices, and a run on a clean offline machine
- [ ] More reliable writing checks (today's matching is pattern-based and can quote the wrong sentence)
- [ ] Human-marked responses before any automatic task mark, and real score data before any band estimate
- [ ] Better local drafting (most small-model drafts still need editing)
- [ ] Higher-quality neural voices (for example Kokoro), and a desktop installer

---

<div align="center">
<sub>Built to run on your own computer. Your answers and recordings stay there.</sub><br/>
<sub>TOEFL® and TOEFL iBT® are registered trademarks of ETS. This product is not endorsed or approved by ETS.</sub>
</div>
