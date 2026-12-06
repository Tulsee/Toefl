# Bandwise — Remaining Work

**Updated December 3, 2026** (first baseline December 2). This is the implementation handoff for the gaps between the working preview and the [full implementation plan](IMPLEMENTATION_PLAN.md). The [technical plan](TECH_PLAN_AND_FEASIBILITY.md) covers the intended architecture, the [README](README.md) covers the features you can run today, and the [implementation report](IMPLEMENTATION_REPORT.md) section 13 explains how this pass was done.

The core platform and three mock forms are implemented. The remaining release work includes independent review, broader model and browser verification, and score calibration. No group has been marked `reviewed`, because no independent review has taken place.

## Study workflow update

- The three full forms are available as timed practice. Opening a form in practice makes it familiar in that profile, so reserve another form for future benchmark evidence. Only reviewed benchmarks with work submitted in each section contribute to the 5.5 evidence counter.
- Practice now has a local drafting queue for all 12 task types. The generator stages accepted packs in the Bandwise data directory. It leaves published content and benchmark approval unchanged.
- Unseen counts and targeted drills use stimulus families, so variants of seen or reserved material do not inflate fresh practice.

## Follow-up audit, December 3, 2026

- Fixed older-database imports that mistook newly added default review fields for content edits. Tested the upgrade on an in-memory copy of the existing database. All seven packs imported and learner history was preserved.
- Confirmed that an approval must record that the editor attempted the questions before seeing the answer key. Malformed or duplicate sentence tiles now return a validation error, and newly rendered audio uses revision-specific filenames.
- The audit passed 52 backend tests, the frontend type check and production build, the content and capacity report, and the session stress test. The installed local model also transcribed an existing recording. The broader speech fixture run could not render its inputs in this Windows session. The earlier Edge result is recorded below. This audit could not reproduce it because headless Edge timed out.
- The [audited Windows bundle](data/release/bandwise-20261203-audited.zip) launched from a fresh extraction with an empty `PATH`. All seven packs loaded, local listening audio resolved, and Faster Whisper imported. SHA-256 `6e515ed23c60a11fe78e935fb2f1f6de1e14b471b9602b0c0701012cf7e6d03b`.
- The three full mock forms and their audio pass structural validation. The pilot remains locked pending independent approvals for the mock questions and reviewed practice for each task. A clean offline Windows test, real-microphone testing, and score calibration remain open.

## Current status

| Area | Available today | Still needed |
| --- | --- | --- |
| Study platform | All 12 task types, guided and timed drills, a short adaptive diagnostic, three full adaptive mocks (hidden until reviewed), mistake review, a searchable resource catalog, and a skills section in every lesson | Independent review so the mocks can open |
| Question bank | 415 draft or checked groups and 1,061 scored interactions. 175 groups are reserved (16 diagnostic, 159 across three mocks); 240 practice groups cover all 12 tasks and all 62 subskills, with at least 10 practice groups for every task | Independent editorial review, then growth toward the public gate |
| Fresh content | 32 rule-based sentence variations in the learner UI; the Ollama drafting CLI works on this machine and has staged drafts for 7 of 12 task types | Editing and review of staged drafts; a stronger model or more prompt work for the five task types that never produced a valid draft |
| Speaking and Writing | Working offline transcription (Faster Whisper base.en), task-aware Writing checks that quote the learner's own sentences, rubric self-marking | Tests with real voices and microphones; human-marked responses before any automatic mark |
| Progress toward 5.5 | Practice evidence and official score history | Reviewed mocks taken under comparable conditions, and external calibration before showing a numeric band estimate |
| Distribution | A 192 MB release zip with no omitted drafts and optional transcription, verified from an extracted folder; Edge browser smoke test; tested backup and restore with recordings | A clean Windows machine with the network off, and manual browser checks with a physical microphone and a screen reader |

The pilot gate (`validate_content.py --target pilot`) now fails **only** on review: 0 of 3 mocks have approved reviews, and no practice task has a reviewed group. All structural, layout, audio, family and duplicate checks pass. The latest verification passed 51 backend tests, frontend type checking, the production build, the Edge smoke test, `scripts/stress_sessions.py` and `scripts/asr_check.py`.

## 1. Review and expand the question bank

**Done**

- **Inventory and capacity report.** `validate_content.py --report` prints, for every form, the interactions, minutes and reviewed count per section and branch. It also prints the practice pool left after reservation and subskill coverage (practice groups, plus whether the lesson names the skill). `--csv PATH` writes one row per group with task, subskills, level, family, review state and owner.
- **Review records.** A group can carry `reviews: [{reviewer, date, revision, decision, attempted_before_key, notes}]`. `review_state: "reviewed"` is rejected unless an `approved` record exists for the current revision, so any revision bump sends the group back for review. The README shows the format.
- **Subskill vocabulary.** Each task's subskills are defined in the exam profile, and the validator rejects unknown names. Existing packs were normalised to the vocabulary, and the three affected groups had their revision bumped.
- **Expansion.** The three mocks add 159 groups. The new `practice-skills` pack (13 groups, audio rendered) fills every subskill that had no practice material once the mocks reserved their groups, and thickens the thinnest pools (announcement, academic talk, email, listen and repeat, choose a response).
- **Practice expansion (December 6).** The `practice-expansion` pack adds 76 draft groups (audio rendered) to the nine smallest practice pools: 16 Choose a Response, 7 Daily Life, 7 Conversation, 8 Announcement, 8 Academic Talk, 8 Email, 7 Academic Discussion, 8 Listen and Repeat and 7 Interview. Every task now has at least 10 practice groups, with B1, B2 and C1 material. Every distractor has a note, and correct answers are spread evenly over options a to d. The near-duplicate check caught two choose-response lines that repeated Mock A, and both were replaced.
- **Lessons.** Every lesson now has a "Skills this task tests" section that names each subskill with a short tip. The coverage report shows 0 gaps.

**Needs a person**

1. An independent English instructor or editor attempts each group before seeing its key. They check for one defensible answer, plausible distractors, specific evidence, level fit, factual accuracy and useful model answers, and listen to every audio clip. Record the decision in `reviews` and only then set `review_state: "reviewed"`. Start with the 159 mock groups. A rejected or edited group gets a revision bump.
2. Confirm provenance and reuse permissions for anything bundled. All shipped items are original AI-assisted drafts labelled as such.
3. Add vocabulary review and spaced retries once there are enough reviewed parallel items.

## 2. Assemble full mocks

**Done**

- Three `kind: "mock"` forms, `content/benchmarks/mock-a.json`, `mock-b.json` and `mock-c.json`, have 53 reserved groups each and different topics throughout. Every path has a Reading routing module plus lower and upper branches (39 items, about 27 minutes), a Listening routing module plus both branches (35 items, 21–23 minutes), the full Writing mix (10 Build a Sentence, 1 email, 1 academic discussion; 23 minutes) and the full Speaking mix (7 Listen and Repeat, 4 interview; about 6 minutes), for about 80 minutes on the longer path. All mock audio is rendered locally.
- Each form passes the layout check: section order, routing and stage-2 modules, both branches, task coverage per path, interaction counts, fixed Writing and Speaking mixes, and local audio for every prompt.
- **Family-level checks.** Groups may share a `family`. A family split between a mock and practice, or across two mocks, is an error. Near-duplicate stimuli (Jaccard overlap of word trigrams ≥ 0.35, same task, different owners) are errors too. The check caught a real case while this pass was being written: a new practice item repeated a Mock A line. The item was replaced.
- Unreviewed mocks stay hidden in the catalog, and starting one returns 409. Tests mark Mock B reviewed in a test database and run it end to end on both routes. They check that review stays locked until the last part, that the served stage-2 groups match the route, and that all four sections are summarised.
- Session creation is repeatable. Every random choice (drill picks, section tests, generated sentences, Build a Sentence shuffles) comes from the session's recorded seed, and replaying a seed on the same history picks the same groups.

**Needs a person**

1. Review the mock groups (section 1). The pilot gate then reports whether all three forms are ready.
2. Take each reviewed mock offline from start to finish on both routes and confirm the results are comparable.
3. After the pilot, grow toward the public gate: 12 full forms, 1,024 reviewed groups and 2,200 reviewed interactions.

## 3. Validate local question generation

**Done**

- Ollama with `qwen3.5:4b` runs on this machine (the earlier HTTP 500 did not recur). Every attempt is logged to `data/draft-packs/attempts.jsonl` with task, level, topic, outcome, reason and duration. `scripts/draft_batch.py --run [--label]` drafts one group per task type, and the summary groups results by prompt version.
- Two batches across all 12 task types (39 attempts):

  | Prompt | Attempts | Staged | Rejected | Timed out | Task types with a draft |
  | --- | --- | --- | --- | --- | --- |
  | v1 (schema only) | 20 | 3 | 15 | 2 | 3 of 12 |
  | v2 (stricter schema, worked example, allowed subskills, 420 s limit) | 19 | 6 | 13 | 0 | 6 of 12 |

  Across both batches, 7 task types have a staged draft: email, academic discussion, listen and repeat, choose a response, conversation, announcement and academic talk. Complete the Words, Daily Life, Academic Passage, Build a Sentence and Interview never produced a valid draft. The most common v2 failures were missing distractor notes, too few distinct options, interview samples at only one level, and malformed cloze brackets. Academic passages take about 4 minutes each on this CPU.
- Prompt changes from the observed failures: in the schema sent to Ollama, evidence, distractor notes, explanations, ids and sample levels are now required. The prompt includes the smallest shipped group of the same task as a format example (copies are still rejected by the near-duplicate check) and the task's allowed subskills.
- Stress check (`scripts/stress_sessions.py`, own server and throwaway data folder):
  - 102 concurrent session requests on 8 threads across all 12 tasks, section tests, the diagnostic and the mocks: no server errors, no repeated group within a session, no reserved group in practice, unreviewed mocks refused, p95 latency about 0.2 s.
  - Unseen-only drills ran out after 3 drills on a 3-group task, with a clean 409 `no_content`; an ordinary drill still worked afterwards. A group counts as seen once its part is submitted.
  - 20 generated-drill requests: 7 succeeded with 32 distinct groups (the whole template), then 13 returned 409 `generation_exhausted` with no repeats.
  - Seed replay matched for all 12 drill tasks and all 4 section tests.

**Spot check of staged drafts (not a review).** The C1 academic talk on bees dates von Frisch's work to "the late 1800s" (it was the 1920s–40s), opens with an incoherent sentence about antelope, and runs 126 words, about half the mock length. One question labelled "inference" asks about a stated fact. The choose-a-response draft has two spoken turns instead of one and two defensible answers. The conversation reverses the student's and lab manager's roles. Small-model drafts need real editing; none was imported.

**Needs a person**

1. Edit and review the staged packs in `data/draft-packs/` before copying any to `content/packs/`. Render and listen to their audio.
2. Decide whether a larger local model is acceptable on the target hardware, then rerun `draft_batch.py --run --label <name>` and compare.
3. Decide whether learners should request material in the app (a generation and review queue); the CLI is the only path today.

## 4. Finish Speaking and Writing feedback

**Done**

- **Transcription works offline.** Faster Whisper is the service's `asr` extra. `setup.bat` installs it, falling back to a plain install if that fails, and `scripts/get_speech_model.py` downloads `base.en` once into `models/`. `start.bat`, `dev.bat` and the portable build find that model automatically.
- **Bug found and fixed.** With PyAV 19, faster-whisper's own decoder passes an argument PyAV no longer accepts, so *every* transcription returned 503. Bandwise now decodes recordings itself (any format PyAV reads, including the browser's WebM/Opus). A damaged or empty file returns a clear 422 ("record it again") instead of "model unavailable". Number words and digits ("fifteen" and "15") now compare as equal, which removed a false difference on every clip.
- **`scripts/asr_check.py`** sends synthetic clips through the same code the review page uses:

  | Clip | Result |
  | --- | --- |
  | Clean (two voices), fast speech, noise at 10 dB and 0 dB SNR, 50 Hz hum, very quiet input, browser WebM/Opus | Transcribed exactly; no false differences; about 1.5 s per 5 s clip on CPU |
  | Learner omitted "at least" | Reported as the only difference |
  | Silence, room noise only, header-only WAV | "No speech detected" |
  | 0.2 s clip | First word only; every missing word listed |
  | Random bytes, empty file | 422 with a clear message |

- **Writing feedback is task-aware.** It never marks or scores.
  - For emails, it finds the sentence that most likely covers each requirement and quotes it, or says none was found. It also checks the greeting against the recipient's title, the sign-off, and informal markers.
  - For discussions, it checks for a stated position and for each classmate named and answered, then looks for a reason, a specific example and linking words.
  - For both tasks, it flags length, long sentences, a lowercase "I", repeated words, and 12 or more words copied from the prompt.

  Every quote is an exact excerpt of the learner's text. The checks find everything in the level-5 sample responses and miss the example and linking words in the level-3 ones. The review page shows each check with "Found" or "Not found", the quote and a tip.

**Needs a person**

1. Record real Listen and Repeat and Interview answers with a physical microphone: several accents, a quiet room, a noisy room. Check timestamps, uncertainty labels and latency, and judge intelligibility by listening. Synthetic voices are far cleaner than real speech.
2. Before any automatic task mark: collect at least 50 held-out responses per open task with two independent human marks, adjudicate disagreements, and meet the plan's gates (≥ 85% within one rubric point, mean absolute error ≤ 0.6).

## 5. Establish readiness evidence for 5.5

Nothing here can be done without people. The dashboard still shows accuracy, coverage, timing and rubric trends, and no band estimate.

**Needs a person**

1. After review, take at least three distinct mocks under comparable conditions, recording form revision, route, timing, interruptions and how open responses were marked.
2. For any numeric estimate: consented, paired mock results and official score reports, with calibration kept separate from held-out validation and errors reported by section near 5.5.

## 6. Verify a complete offline build

**Done**

- Audio is rendered for `pilot-ls-equipment-return` and `pilot-sp-learning-shared-space`, all three mocks and `practice-skills`. The content status reports 0 listening groups without audio.
- Release zip built **without** `--omit-unrendered-drafts` and **with** `--include-transcription`: `data/release/bandwise-20261203.zip`, 192 MB, SHA-256 `f476065bcd3e7a87f28e5afd010b20c50c52f4ec25a90c617a2f992aa17339e9`. `BUILD.json` lists no omissions. Model weights are not included. The bundle contains `scripts/get_speech_model.py`, and `launch_bundle.py` uses any model placed in `models/`.
- The zip was extracted outside the repository and started with its own `Start Bandwise.bat` and bundled Python. The web app was served, all 7 packs imported, drills started, the diagnostic opened, an unreviewed mock was refused, and faster-whisper imported.
- `node scripts/browser_smoke.mjs` passed in Microsoft Edge: catalog, offline generated drill and feedback, official scores, simulated microphone.
- Tests cover backup and restore with a real recording upload, a self-mark and a submitted session. The restored database matches and the recording bytes are identical, and restoring over an existing folder is refused. A pack revision test checks that an earlier attempt keeps its original revision, responses and grades in review while new sessions get only the new revision.
- Build a Sentence no longer leaks the answer order. Chunks get per-session opaque tokens and a per-session shuffle that never shows an accepted order. The token key lives in `data/token.key`, outside the database, so a data export cannot recreate it.

**Needs a person**

1. Run the zip on a clean Windows account or VM with the network disabled and no uv, Node or Python installed. The check above ran on the development machine.
2. In a real browser: a physical microphone, timed playback, timer expiry, reload and resume, keyboard-only use and a screen reader. Check that answers stay hidden during timed work.
3. Complete a full reviewed mock offline once the review exists, and back up and restore real practice data on the target machine. Record the browser, model and observed failures in the release notes.

```powershell
uv run --project services/local_api python scripts/generate_audio.py
npm --prefix apps/web run build
uv run --project services/local_api python scripts/package_offline.py data/releases/Bandwise-Windows-x64.zip --include-transcription
node scripts/browser_smoke.mjs
```

## Suggested order

1. Independent review of the three mocks, then of the practice pool. This is the only blocker for the pilot gate.
2. In parallel: real-microphone transcription tests, and a clean-VM run of the release zip.
3. Then: editing the staged drafts, collecting human-marked responses, and the official-score comparisons needed for any automatic mark or readiness claim.
