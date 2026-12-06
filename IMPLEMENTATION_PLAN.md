# TOEFL iBT Study Platform — Implementation Plan

**Goal:** Build a self-contained study platform for reaching an overall TOEFL iBT **5.5 (C1)**.  
**Exam baseline:** TOEFL iBT format effective January 21, 2026. Official and independent sources reviewed December 2, 2026. See Section 5 for the internet resource catalog.  
**Project starting point:** Empty workspace. This document defines the proposed build and its acceptance criteria.

## 1. What the finished repository delivers

A learner can clone the repo, run the documented setup, open the app, and prepare from a first diagnostic through full mock exams. The app contains the instruction, prompts, media, answers, explanations, model responses, marking guides, and progress history needed for that workflow.

- **Learn** with an exam handbook, twelve task guides, worked examples, a skill library, vocabulary and grammar review, and annotated audio and writing samples.
- **Practice** any section, task type, or subskill by difficulty or topic. Finish a short drill, take a timed section, or start a four-section mock.
- **Get marked** immediately on objective responses. Get evidence-based feedback on writing and speaking, with a local self-marking workflow available for every prompt.
- **See a path toward 5.5** through a diagnostic, a practice queue, first-attempt performance, a mistake log, retries, and recent mock evidence.
- **Keep getting new material** through a large versioned bank, fresh set assembly, local content generation, and reviewed content packs. Keep full mocks, familiar review material, and new questions identifiable in the interface.
- **Study offline after setup.** Bundle the learner material and media with the release. Provide a scripted setup for any external tooling or model weights and a documented offline install bundle. Daily practice requires the local app, with no browser searches, paid API keys, or external study accounts.

Default to a single learner on one computer, an overall goal of 5.5, and optional section minimums and exam date. Keep the design extensible without adding accounts, hosting, or collaboration to the first release.

## 2. Exam profile to implement

The current exam runs **Reading → Listening → Writing → Speaking**. Reading and Listening are two-stage adaptive. Each begins with a routing module and then presents one of two difficulty modules. Writing and Speaking are linear within a form. Use the published section totals as upper bounds for the current profile and store exact simulator composition and timings in versioned configuration. The timed work estimates below exclude directions. ETS advises allowing about two hours for the test experience. [ETS test content](https://www.ets.org/toefl/test-takers/ibt/about/content.html?version=after-jan-2026) · [ETS blueprint](https://www.ets.org/pdfs/toefl/toefl-ibt-test-specifications-2026.pdf)

| Section | Published maximum | Base time up to | Mock implementation |
| --- | ---: | ---: | --- |
| Reading | 50 items | 30 min | Routing module → lower or upper module |
| Listening | 47 items | 29 min | Routing module → lower or upper module |
| Writing | 12 items | 23 min | 10 sentence-building items, 1 email, 1 academic discussion |
| Speaking | 11 items | 8 min | 7 repetition prompts in one scenario, 4 questions in one interview |

Implement the published writing response windows of 7 minutes for the email and 10 minutes for the academic discussion. For Listen and Repeat, configure the 8–12 second response windows by prompt. For Take an Interview, allow 45 seconds per response. The exam profile records the source, effective date, and justification for each configurable limit. Where public specifications give ranges or omit operational details, document the simulator choices in the handbook and version them with the profile. [ETS test overview](https://www.ets.org/pdfs/toefl/toefl-ibt-test-overview.pdf)

ETS reports section and overall scores from 1 to 6 in half bands. The official overall uses the mean of the four section bands rounded to the nearest half band. For example, section results of 5.0, 5.5, 5.0, and 5.5 average to 5.25 and round to 5.5. A section minimum is a separate setting. Implement this arithmetic for entered official scores and for any future calibrated estimates. The handbook should also explain the temporary comparable 0–120 overall scale. [ETS score reporting](https://www.ets.org/toefl/test-takers/ibt/scores/understand-scores.htm.html) · [ETS score scale and CEFR](https://www.ets.org/toefl/institutions/ibt/score-scale-update.html)

## 3. Curriculum and task implementation

Every task gets a lesson, step-by-step worked example, guided drill, timed drill, and post-attempt review. The subskills below are the app's practice filters. Store them separately from ETS task types so a new practice filter does not require a new exam schema. [ETS task examples and timing](https://www.ets.org/pdfs/toefl/toefl-ibt-test-overview.pdf) · [ETS subskill blueprint](https://www.ets.org/pdfs/toefl/toefl-ibt-test-specifications-2026.pdf)

| Section and ETS task | Lessons and subskill filters | Practice and feedback |
| --- | --- | --- |
| Reading — Complete the Words | Word forms, affixes, spelling, agreement, collocations, clues across sentences | Use a short passage with its opening sentence intact and ten partial words. Mark each missing-letter response and explain the grammatical or contextual clue. |
| Reading — Read in Daily Life | Purpose, audience, instructions, schedules, scanning, implied meaning | Present notices, messages, schedules, and similar short texts. Highlight the evidence for the correct answer and explain misleading options. |
| Reading — Read an Academic Passage | Main idea, detail, inference, reference, vocabulary in context, rhetorical purpose, idea relationships | Keep the passage and associated questions together. Show the supporting passage span and the inference or reasoning needed. |
| Listening — Listen and Choose a Response | Intent, register, indirect requests, conversational function | Play a short utterance and offer response choices. Explain which reply fits the situation and why similar replies miss the speaker's intent. |
| Listening — Listen to a Conversation | Speaker goals, problem and solution, attitude, inferred meaning, next steps | Use distinct voices and show time-aligned evidence and note-taking examples after submission. |
| Listening — Listen to an Announcement | Purpose, audience, logistics, exceptions, required action | Use campus or class announcements. Reveal the transcript and explain details such as which condition or deadline matters. |
| Listening — Listen to an Academic Talk | Gist, organization, supporting examples, argument relationships, implied meaning | Use short talks on varied subjects. Reveal timestamped evidence and a sample outline after submission. |
| Writing — Build a Sentence | Word order, questions, clauses, modifiers, agreement | Provide a context and movable chunks, with keyboard controls. Check the submitted sequence against approved alternatives and explain the construction. |
| Writing — Write an Email | Addressing requirements, purpose, tone, register, organization, clarity | Provide a scenario and explicit requirements. Mark with a task rubric and highlight covered and missing requirements. Include contrasting original responses with commentary. |
| Writing — Write for an Academic Discussion | Clear position, relevant support, examples, cohesion, contributing to discussion | Present a teacher question and two student posts. Give evidence-linked feedback on the learner's argument and show more than one defensible approach. |
| Speaking — Listen and Repeat | Accurate recall, function words, inflections, phrasing, stress, intelligibility | Play one sentence at a time in a coherent scenario. Record each response, compare it with the reference during review, and flag uncertain transcription separately. |
| Speaking — Take an Interview | Direct answers, reasoning, elaboration, fluency, intelligibility, grammar and vocabulary | Play a four-question sequence progressing from experience to broader opinion. Capture responses individually and include timed model recordings and annotated transcripts. |

### In-app reference library

- **Exam handbook:** format and navigation, question types, timers, audio and microphone setup, scoring, first diagnostic, and interpretation of practice results.
- **Skill lessons:** evidence finding, academic discourse markers, note-taking, paraphrase, sentence structure, active vocabulary, email register, argument support, speaking clarity, and time management. Cross-link each lesson with relevant questions and mistake categories.
- **Example library:** original answer explanations, alternate accepted answers where applicable, and stronger and weaker responses with specific evidence for the mark. Offer at least two annotated reference levels for every curated open-ended prompt or group.
- **Review resources:** a searchable glossary, vocabulary cards with examples and audio where useful, error-specific refreshers, and personal notes linked to attempts. Bundle search indexes and all dependent images, transcripts, and audio.

## 4. Learner experience

| Mode | What the learner does | Feedback and navigation |
| --- | --- | --- |
| Learn | Browse a lesson, work through an example, then try a few questions | Reveal explanations during the lesson and link to a matching drill. |
| Drill | Select a subskill, task, difficulty, or weak area | Mark on submit. In guided mode allow hints, replay, and transcript as appropriate. Record use of assistance. |
| Timed section | Run a Reading, Listening, Writing, or Speaking section | Apply profile timers, replay and navigation rules, and delay feedback until submission. |
| Full mock | Complete all four sections in a single form | Keep answer keys out of the active exam UI. Reveal scores and review after submission. Use reserved reviewed content for benchmark mocks. |
| Review | Compare responses, audio, evidence, and model answers | Save a mistake, annotate it, retry a parallel question, or add a term to review. |

On first run, show a mic and audio check, allow a short diagnostic covering all four skills, and set the initial queue from the result. Preserve writing drafts and recording files locally. If recording fails, mark the affected response as a technical problem and allow a new practice attempt. Record lost or interrupted benchmark attempts separately. Use saved deadlines so reloads cannot reset timed work. Allow the learner to resume drills and review, with timed results identified by interruption or assist status.

The dashboard should answer three questions: what to practice next, which skills are improving, and what evidence exists for the 5.5 goal. Rank next drills by repeated errors, recent unassisted attempts, and gaps in skill coverage. Show per-task accuracy and pace, writing and speaking rubric trends, and first-seen performance separately from repeats. For a readiness review, require evidence from at least three recent, distinct, completed reserved mocks under comparable conditions, with coverage in all sections. Until section bands are calibrated, report skill evidence and uncertainty without a numeric readiness prediction.

## 5. Content research, sourcing, and release

### What goes in the repo

Use the multi-source catalog below for content discovery, lesson development, and comparison. Use current ETS publications as the authority on the exam and scoring. Write the learner-facing lessons, questions, keys, scripts, explanations, and rubric commentary in original language. Support imports of material explicitly cleared for repository redistribution, including derivative and audio use where relevant. Keep a small source catalog for reference-only materials. The core study experience uses local content regardless of whether those references are reachable. [ETS teacher resources](https://www.ets.org/toefl/teachers-advisors-agents/ibt/teaching/preparing-students.html) · [ETS licensing policy](https://www.ets.org/legal/permissions/licensing.html)

Each content record carries origin, author or generator version, asset rights and attribution, first publication date, last review date, exam profile, review state, difficulty tag, topic, subskills, and an immutable revision. Publish only original or distribution-cleared content. Exclude paid-bank copies, recalled live questions, and unofficial dumps from imports and generation inputs. The platform's definition of “latest” is newly authored practice aligned with the latest verified public exam format. Display creation and verification dates explicitly.

### Internet resource catalog — reviewed December 2, 2026

The research covered official exam documentation, independent and commercial test prep, books and courses, academic English resources, open textbooks and archives, and speech datasets. The catalog is a starting inventory maintained over time. Public pages, paid course inventories, and new releases change continuously. Each row describes the offering supported by the linked provider or rights holder. A provider's “2026” label is recorded as a claim until the specific artifact passes the format checklist below.

Use four catalog dispositions. **Specification** governs an exam or assessment decision. **Reference** supplies a comparison or teaching idea and stays a source link and original maintainer summary. **Candidate** can enter the item-level rights and quality review for offline use. **Hold** identifies legacy content, an unverified edition, or terms that require a separate decision. Public access, a free download, and a purchase are three kinds of access. Repository redistribution and adaptation require their own evidence.

#### Official exam, practice tests, and marking

| Resource | Access and coverage | Repo decision |
| --- | --- | --- |
| ETS current test content and overview | Public. Exam order, four sections, timing, task descriptions, and examples. | **Specification.** Implement versioned profiles and original task guides. [Test content](https://www.ets.org/toefl/test-takers/ibt/about/content.html?version=after-jan-2026) · [Overview with sample tasks](https://www.ets.org/pdfs/toefl/toefl-ibt-test-overview.pdf) |
| ETS blueprint and Technical Manual | Public. Task specs, adaptive design, constructs, and score interpretation. | **Specification.** Use for exam rules and to distinguish published design from simulator assumptions. [2026 blueprint](https://www.ets.org/pdfs/toefl/toefl-ibt-test-specifications-2026.pdf) · [Technical Manual](https://www.ets.org/research/policy_research_reports/publications/report/2025/khnn.html) |
| ETS score reports and CEFR mapping | Public. Half-band reporting, rounding, and 5.5/C1 interpretation. | **Specification.** Build an original score guide and formula fixtures. [Understanding scores](https://www.ets.org/toefl/test-takers/ibt/scores/understand-scores.htm.html) · [Scale guidance](https://www.ets.org/toefl/institutions/ibt/score-scale-update.html) |
| ETS Speaking and Writing scoring guides | Public PDFs. Separate criteria for the two speaking tasks and both open writing tasks. | **Specification.** Use as evidence for scoring dimensions and author local descriptors and anchors. [Speaking](https://www.ets.org/pdfs/toefl/speaking-rubrics.pdf) · [Writing](https://www.ets.org/pdfs/toefl/writing-rubrics.pdf) |
| ETS Full-Length Practice Tests 1 and 2 | Public 2026-aligned PDFs, with audio from the teacher resource page. The PDFs adapt the material for paper. | **Reference.** Check item structure, keys, and media sequencing during renderer QA. [Test 1](https://www.ets.org/pdfs/toefl/toefl-ibt-full-length-practice-test-1.pdf) · [Test 2](https://www.ets.org/pdfs/toefl/toefl-ibt-full-length-practice-test-2.pdf) · [Audio index](https://www.ets.org/toefl/teachers-advisors-agents/ibt/teaching/preparing-students.html) |
| ETS Teacher Practice Tests 1–5 | Public index with PDF/audio pairs. Includes Reading and Listening keys. | **Reference.** Register seven listed forms across both ETS practice-test collections and confirm uniqueness by artifact before counting them as distinct exemplars. [Teacher resource index](https://www.ets.org/toefl/teachers-advisors-agents/ibt/teaching/preparing-students.html) |
| ETS lesson plans and scored speaking samples | Public lesson PDFs for all four sections, selected audio, and a speaking sample collection. | **Reference.** Design instruction, listening exercises, and original marking anchors. Inspect the sample task format before using it in a calibration protocol. [Plans and samples](https://www.ets.org/toefl/teachers-advisors-agents/ibt/teaching/preparing-students.html) |
| ETS TestReady and student preparation | Official online prep, with free-account material and additional offerings. | **Reference.** Compare diagnostic, test, review, and feedback workflows. Keep learners' daily practice independent of the account. [Student preparation](https://www.ets.org/toefl/test-takers/ibt/prepare.html) · [TestReady](https://goglobal.ets.org/try-the-toefl-test-for-free) |
| ETS and Study.com Official TOEFL Test Prep | Commercial partner course announced for the enhanced exam. | **Reference.** Compare adaptive preparation, lessons, and feedback where visible on provider pages. [ETS announcement](https://www.in.ets.org/newsroom/toefl-studycom-partnership.html) · [Study.com methodology](https://study.com/toefl/preparation/how-was-studycom-official-toefl-test-prep-built-with-ets.html) |

#### Independent and commercial practice, books, and courses

| Resource | Access and coverage | Repo decision |
| --- | --- | --- |
| TST Prep | Public 2026 mock page plus free preparation materials. Individual PDFs and links have their own access conditions. | **Reference.** Compare complete forms, answer explanations, and guided section drills. [Current mock](https://tstprep.com/articles/toefl/complete-practice-test-for-the-toefl-test/) · [Resource index](https://tstprep.com/free-toefl-resources/) |
| Test Resources / TOEFL Resources | Public current-format practice inventory; dedicated Writing and interview examples. | **Reference.** Compare prompt design, example responses, and teaching explanations. [2026 practice inventory](https://www.toeflresources.com/practice-questions-for-the-new-toefl-january-2026-and-beyond/) · [Writing examples](https://www.toeflresources.com/sample-toefl-essays/) · [Interview practice](https://www.toeflresources.com/blog/new-toefl-take-an-interview-practice-test/) |
| Magoosh | Freemium platform. The free current-format practice asks for an email and offers a full test or section choices. | **Reference.** Compare sectional diagnostics, adaptive flow, and reports. [Free mock](https://toefl.magoosh.com/practice_tests/free) |
| TestGlider | Commercial simulator with a published 2026 mock rollout. | **Reference.** Check individual current forms and compare timers, routing behavior, and result presentation. [Updated mock announcement](https://blog.testglider.com/testglider-pre-releases-the-new-toefl-mock-tests/) |
| BestMyTest | Public 2026 redesign guide and online practice offerings. The provider also publishes older practice pages. | **Reference.** Check individual task lists before using an item as a current-format example. [2026 guide](https://www.bestmytest.com/id/toefl/2026-redesign) · [Practice catalog](https://www.bestmytest.com/toefl/practice-test) |
| Arno | Provider advertises a free bank for all 12 current task types. | **Reference.** Compare task filtering, breadth, and repeat-practice metrics. [Question bank](https://goarno.io/toefl/practice-free-unlimited-practice-questions) |
| EnglishWithIsa | Public 2026 task practice from a TOEFL tutor. | **Reference.** Compare task-by-task teaching and interactive drills. [Practice hub](https://englishwithisa.com/toefl/toefl-practice/) |
| GoodMocks | Free current-format section PDFs with keys or response examples. Its listening PDF describes scripts to read aloud. | **Reference.** Compare printable review and accessibility; check the online player independently for audio and timing. [Section PDFs](https://goodmocks.com/toefl/practice-test-pdf) |
| PrepDrills | Public 2026 printable mock and an online free-account practice offering. | **Reference.** Compare task-specific explanations and report presentation. [Mock and PDF](https://prepdrills.com/toefl-practice-test/) |
| Test Prep Guides | Public current-format shortened test with audio and all 12 task types, per provider. | **Reference.** Compare coverage for a short four-skill diagnostic. [Practice test](https://testprepguides.com/toefl/practice-test/) |
| Bright Sprouts Academy | Public mock page labeled for the 2026 test. | **Reference.** Compare section counts and content coverage. Audit any adaptive behavior as a separate check. [Mock 1](https://brightsproutsacademy.com/mock-tests/toefl/mock-1) |
| TOEFLuent | Provider lists multiple current-format practice tests and AI feedback. | **Reference.** Compare sequence of practice sets and speaking/listening review. [Practice catalog](https://toefluent.app/) |
| PrepScore | Provider advertises a current-format diagnostic, practice bank, and adaptive mock. | **Reference.** Compare feedback evidence and readiness-report labels. [PrepScore TOEFL](https://toefl.prepscore.ai/) |
| My Speaking Score | Current Speaking examples and feedback discussion for the repetition and interview tasks. | **Reference.** Map high-value feedback features for playback and coached retries. Provider metrics do not calibrate our scorer by themselves. [2026 Speaking example](https://www.myspeakingscore.com/blog/toefl-speaking-4-0-in-listen-and-repeat-2-5-in-the-interview) |
| Barron's TOEFL iBT Premium, 19th edition | Paid book and online audio. Publisher identifies the July 2026 edition as updated for the new format. | **Reference.** Track the exact edition by ISBN and use it for course structure comparisons if access is obtained. [Publisher listing](https://www.simonandschuster.com/books/TOEFL-iBT-Premium-Nineteenth-Edition-Prep-Book-with-10-Practice-Tests-%2B-Comprehensive-Review-%2B/Pamela-J-Sharpe/Barrons-Test-Prep/9798349703164) |
| McGraw Hill official ETS guidebooks and Kaplan TOEFL Prep | Commercial catalogs. These listings are insufficient to establish the format of every edition or course asset. | **Hold.** Check ISBN, item types, and practice-media versions before any current-format use. [McGraw Hill](https://learn.mheducation.com/official_toefl_guides.html) · [Kaplan](https://www.kaptest.com/toefl) |
| ETSx Insider's Guide on edX | Online course listing and a separately discoverable older syllabus. | **Hold.** Match the specific course run and regional edition to the current target exam before using it for format or timing. [Course listing](https://www.edx.org/learn/test-prep/educational-testing-service-toefl-r-test-preparation-the-insiders-guide) · [2019 syllabus](https://studio.edx.org/asset-v1%3AETSx%2BTOEFLx%2B2T2019%2Btype%40asset%2Bblock%40Course_Syllabus_MOOC_R6__ADA.pdf) |
| GregMAT TOEFL | Provider describes the material as the July 2023 version. | **Hold for exam practice.** Index selected evergreen skill topics if useful and create fresh drills under the current profile. [Provider format note](https://help.gregmat.com/en/article/gregmat-for-toefl-paip45/) |

#### English development, academic content, and reusable asset candidates

| Resource | Coverage | Repo decision |
| --- | --- | --- |
| Council of Europe CEFR Companion Volume | Proficiency descriptors for reception, production, and interaction. | **Specification for CEFR skill descriptions.** Use to ground original C1 milestones. ETS controls the TOEFL band mapping. [CEFR descriptors](https://www.coe.int/en/web/common-european-framework-reference-languages/cefr-descriptors) · [Companion Volume](https://www.coe.int/en/web/common-european-framework-reference-languages/cefr-companion-volume-and-its-language-versions) |
| British Council LearnEnglish | CEFR-level skills practice and advanced English material. | **Reference.** Identify gaps in listening, reading, and communication instruction and write local practice. [C1 resource index](https://learnenglish.britishcouncil.org/level/understand-your-level/c1-advanced) |
| Purdue OWL, UNC Writing Center, Manchester Academic Phrasebank | Academic writing, organization, revision, register, and rhetorical functions. | **Reference.** Use to plan original writing lessons. Verify the terms of any specific asset proposed for bundling. [Purdue OWL](https://owl.purdue.edu/owl/general_writing/academic_writing/index.html) · [UNC Writing Center](https://writingcenter.unc.edu/tips-and-tools/) · [Academic Phrasebank](https://www.phrasebank.manchester.ac.uk/about-academic-phrasebank/) |
| University of New Mexico Core Writing OER | Writing, reading, rhetoric, and revision. Collection defaults to CC BY 4.0 with marked exceptions. | **Candidate.** Curate compatible excerpts and write TOEFL-specific examples and drill keys. [Collection and license](https://nmoer.pressbooks.pub/unmcorewriting/) |
| University of Minnesota Writing for Success and Humanities LibreTexts | Composition, grammar, paragraphs, style, and revision. | **Candidate.** Verify the chosen edition or page and its embedded content before adaptation. [Writing for Success](https://open.lib.umn.edu/writingforsuccess/) · [LibreTexts example collection](https://human.libretexts.org/Courses/Chabot_College/English_and_Composition) |
| Cambridge English Grammar Today and Princeton WordNet | Grammar usage, vocabulary, and lexical relationships. | **Reference** for Cambridge lesson design. **Candidate** for a curated WordNet-backed vocabulary index with its notices. [Cambridge Grammar](https://dictionary.cambridge.org/us/grammar/british-grammar/) · [WordNet license](https://wordnet.princeton.edu/license-and-commercial-use) |
| OpenStax | Textbooks spanning biology, sociology, economics, computing, and writing. | **Candidate.** Check the exact edition, page, and assets. For example, current Biology 2e lists CC BY-NC-SA 4.0. Route material with incompatible conditions to reference-only, or author a fresh passage from independently verified facts. [Licensing update](https://openstax.org/blog/openstax-licensing) · [Biology 2e preface](https://openstax.org/books/biology-2e/pages/preface) |
| The Open University OpenLearn and University of Ottawa OER guide | Academic subjects, study skills, and discovery of open English textbooks. | **Candidate.** Use each resource's license and credit lines. A discovery index does not establish rights for linked resources. [OpenLearn FAQ](https://www.open.edu/openlearn/about-openlearn/frequently-asked-questions-on-openlearn) · [Ottawa English OER guide](https://ecampusontario.pressbooks.pub/uottawaoerdisciplineversion2/chapter/english/) |
| NOAA, USGS, and NASA | Academic topics and science media covering water, climate, oceans, geology, and space. | **Candidate.** Verify rights and third-party credits for each asset, then adapt eligible material or author original passages with fact citations. [NOAA education](https://www.noaa.gov/education/resource-collections/about) · [USGS Water Science School](https://www.usgs.gov/water-science-school) · [USGS credits](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) · [NASA media guidance](https://www.nasa.gov/nasa-brand-center/images-and-media/) |
| Project Gutenberg and LibriVox | Historical text and read-aloud material. | **Candidate.** Check the text and recording individually, including applicable territory, original work status, and notices. Use for supplemental reading, listening, or shadowing. [Project Gutenberg permission policy](https://www.gutenberg.org/policy/permission.html) · [LibriVox public-domain policy](https://librivox.org/pages/public-domain/) |
| Wikimedia Commons | Images, diagrams, audio, maps, and other media for task scenarios. | **Candidate.** Use file-level rights, attribution, and license evidence. [Commons reuse guidance](https://commons.wikimedia.org/wiki/Commons%3AReuse) |
| BBC Learning English, ELLLO, and TED | Conversational English, listening scripts, and talks. | **Reference.** Use to study recording style, voice variation, and discourse patterns. Verify specific permissions before any distribution or adaptation. TED's usage rules matter for edited clips. [BBC example worksheet](https://downloads.bbc.co.uk/learningenglish/features/6min/260115_6_minute_english_what_english_phrases_really_mean_worksheet.pdf) · [ELLLO conversations](https://www.elllo.org/english/Mixers/) · [TED usage policy](https://www.ted.com/about/our-organization/our-policies-terms/ted-talks-usage-policy) |
| VOA Learning English and U.S. Department of State American English | Graded audio, stories, and teacher resources. | **Reference by default.** Review specific content permission, credit, and third-party terms before promoting an asset to candidate. [VOA Learning English](https://learningenglish.voanews.com/) · [VOA content requests](https://learningenglish.voanews.com/p/6861.html) · [American English stories](https://americanenglish.state.gov/resources/voa-american-stories) |
| OpenSLR LibriSpeech and Mozilla Common Voice | Speech clips and transcripts with multiple voices. OpenSLR identifies LibriSpeech as CC BY 4.0. | **Candidate for audio/ASR engineering checks.** Pin the dataset release and confirm its terms. Use suitable clips to test transcription and audio playback. Rubric calibration needs consented, task-specific spoken responses and human marks. [LibriSpeech](https://www.openslr.org/12/) · [Common Voice terms](https://commonvoice.mozilla.org/en/terms) |

#### Implementation from research to local study packs

| Deliverable | First inputs | Offline output and release check |
| --- | --- | --- |
| Current exam and marking reference pack | Official exam blueprint, public scoring guides, CEFR descriptors, and worked-example comparisons across providers | Original handbook and 12 task guides, scoring walkthroughs and rubric anchors. Every official exam rule has a source and verified date. |
| Reading and vocabulary packs | Science and humanities inputs from multiple cleared sources, such as government resources, open texts, and licensed lexical data | Original or cleared adapted passages, cloze exercises and comprehension items with keys and evidence. Verify sourced facts and enforce item family separation from benchmarks. |
| Listening and Speaking media packs | Original campus, daily-life, and academic scripts; eligible media from the open catalog and authorized speaker recordings | Locally playable audio, aligned transcripts, prompt timing, varied voices, and evidence-linked answers. Generate original timed scripts when third-party recordings do not fit the task. |
| Writing and response-model packs | Exam-task sources plus eligible composition OER and original response authors | Original prompts, grammar drills, annotated examples, and marking guides. Review examples and feedback against current task requirements. |
| Benchmark and diagnostic packs | Official format evidence and several independent practice offerings for comparison | Repo-authored reserved mocks and a shorter diagnostic, with coverage, timing, route, scoring, and answer visibility checks. External question counts never contribute to the repo release quotas unless items pass redistribution and publisher review gates. |

**Catalog model.** Add a structured registry under `content/sources/`. Use source IDs and artifact IDs so PDFs, audio, answer keys, course runs, and book editions each have independent checks. Record title, author or publisher, canonical URL, release or publication date, accessed and last checked dates, section/task/subskill tags, artifact type, locale, format status, access requirements, published claims, artifact inspection status, license and terms URLs, permitted uses, attribution, derivative and redistribution conditions, checksum for permission-cleared downloads, review notes, and linked local derivatives. Allow lookup by skill, task, exam profile, cost/access, date, rights status, and offline availability. Public catalog summaries should be readable within the app. Source links are available for verification and optional further reading.

**Format review.** On a resource-by-resource basis, compare effective date, section order, task names, group composition, media behavior, timing rules, and scoring terminology with the ETS profile. Classify artifacts as **2026 aligned**, **provider claims 2026**, **partly aligned**, **legacy**, **general English**, or **unverified**. Check individual pages within mixed catalogs. Tag July 2023 mocks and retired task formats as legacy. Use transferable skills independently of the legacy exam structure. When prep sources disagree about the real exam, resolve the claim against the current ETS source and document any simulator choice. Check repeats across providers and editions before counting unique references.

**Rights and ingestion.** Use three independent permissions for each artifact: human reference, input to automated generation or adaptation, and redistribution in a repo or release. Default uncertain uses to reference-only. Preserve attribution, source URL, license version, required notices, and a record of changes for approved assets. Review ShareAlike, NonCommercial, NoDerivatives, territorial, voice consent, and third-party terms against the actual release and the intended transformations. Keep accepted content licenses in the pack manifest. Disallow pending assets in the build, exports, and generator inputs. Paid resources and free copyrighted tests can guide the design through original notes and checks. The default learner build uses resources the repo is authorized to distribute. [Creative Commons licenses](https://creativecommons.org/share-your-work/cclicenses/) · [ETS licensing](https://www.ets.org/legal/permissions/licensing.html)

**Discovery and maintenance.** In the first research pass, record each catalog row and follow every linked first-party index to its concrete forms, lessons, and media references. Search across all 12 exact task names, all four skills, grading and feedback, core English skills, open source asset types, and exact dates or book editions. Deduplicate mirrors, affiliates, and renamed pages by publisher, title, version, and asset identity. Use portfolios, course excerpts, and free samples as evidence for visible features only. Run periodic link and change checks where provider terms allow, review substantive source changes manually once a month, and store the scan date and review decision. Update the catalog when a new provider, artifact, or replacement edition is found. Publish a research changelog alongside learner content packs.

### Public release content targets

The following figures are initial release goals, measured in **groups**. A group can contain a shared passage or audio track and multiple scored responses. The app shows group and response counts separately.

| Section | Minimum reviewed group targets |
| --- | --- |
| Reading | 60 Complete the Words passages, 60 Daily Life texts, 60 Academic Passages |
| Listening | 300 Choose a Response items, 60 conversations, 50 announcements, 50 academic talks |
| Writing | 240 Build a Sentence items, 36 email prompts, 36 discussion prompts |
| Speaking | 36 seven-sentence repetition scenarios, 36 four-question interviews |

Require **1,024 reviewed groups**, **at least 2,200 scored interactions**, and **12 reserved four-section mocks** at public release. Reserve their items, passage and audio groups, and near-duplicate families from ordinary drills. Commit validated mock manifests and enforce disjointness across reserved forms, including both branches when reserving a complete adaptive form. Run a capacity check against the actual manifest counts as soon as the blueprint is modeled. Increase task-specific inventory where reservations would leave an undersupplied drill pool. Issue a distinct practice mock when the reserved inventory is exhausted.

Curate across campus life, everyday situations, social sciences, natural sciences, humanities, technology, and other suitable topics. Cover accessible foundation levels through C1-focused practice with stretch items. Treat author difficulty tags as editorial estimates until outcome data supports adjustment. For objective questions, require one defensible keyed answer per choice item, a rationale for distractors, and textual or audio evidence. For creative tasks, require a scoring guide, acceptable response characteristics, and examples rather than a single required wording.

### Content lifecycle

1. **Research and plan.** Record the current format, rights, source revision, known build assumptions, and coverage gaps. Assign a topic, task, difficulty target, stimulus type, and skill tags.
2. **Draft a complete group.** Create original stimulus, questions, keys or rubric, explanations, evidence spans, scripts, media, and sample responses as applicable. Write text with stable IDs for lines, options, blanks, and time-aligned transcript segments.
3. **Run automated checks.** Validate schema, answer references, guidelines for counts and lengths, transcript and media integrity, and newness. Reject broken packs before any record becomes available.
4. **Review.** Solve the item independently before looking at the key. Check answer ambiguity, evidence, level, factual claims, cultural assumptions, accessibility, audio intelligibility, and rubric consistency. Listen to all timed audio selected for benchmark forms.
5. **Publish an immutable pack.** Include the manifest, assets, changelog, coverage report, and checksums. Stage imports and commit atomically. Revisions retain old attempt references. Withdraw flawed items from new sets and flag affected historical results in review.
6. **Maintain freshness.** Schedule a monthly maintainer check of ETS source pages and local coverage. Track content verified, changed, reviewed, and retired. If the exam changes, create a new profile, revalidate impacted content and mocks, and preserve historical attempts under the prior profile. Deliver updates with tagged repo releases and importable packs.

## 6. Fresh sets and new questions

Build three mechanisms so practice stays useful beyond the initial bank.

1. **Assemble fresh sets from reviewed questions.** A seeded builder fills task, difficulty, topic, and timing slots. It prefers unseen groups and excludes near-duplicates and reserved groups. In each adaptive section, select both candidate branches at creation, then persist the routed branch after the first module is scored. Keep the selected form stable across reloads and app upgrades.
2. **Create original practice with a local generator.** Use deterministic author-approved templates for suitable cloze and sentence-building patterns and a local language model for new passages, dialogues, lectures, prompts, explanations, and response examples. Use a local text-to-speech backend for draft audio. Store the generator configuration, content hashes, accepted drafts, and rejected drafts. Provide a queue for creating and reviewing batches through the app.
3. **Add reviewed packs indefinitely.** Keep release pack format stable and document authoring, review, and import. Let maintainers revise the generator, add content, and publish versioned packs without rebuilding the player.

A new set can be a new combination of previously seen material. Count an interaction as **new to the learner** only when its item family and stimulus family are unseen. Compute normalized hashes for exact duplicates and compare text or transcript similarity and structural signatures for near-duplicates. Calibrate similarity thresholds against a labeled duplicate sample. Track known families and cooldowns so a few altered words or reordered options do not inflate the fresh count. Show the available unseen supply per task. If the supply runs out, offer queued generation, a clearly labeled draft-practice mode for validated generated content, or deliberate review.

All generated drafts must pass structural, evidence, duplicate, audio, and rights checks before any learner use. Label automatically checked drafts and allow ambiguous outputs to be reported or discarded. Eligibility for scored benchmarks requires human review. Cap individual generator jobs by time, attempts, memory, and requested volume. Persist progress and expose rejection reasons. Continuous generation provides an ongoing supply within available hardware and review capacity. A finite offline bank can only promise finite unseen content by itself.

## 7. Scoring and feedback

| Response type | Marking implementation | Review evidence |
| --- | --- | --- |
| Choices | Compare the selected option ID with the versioned key. Score blanks and skipped items consistently. | Correct choice, evidence span or timestamp, explanation, distractor reasons. |
| Missing letters | Apply documented normalization and approved variants. Keep meaningful spelling and word-form distinctions. | Completed word, relevant spelling or grammar rule, and context clue. |
| Sentence tiles | Compare ordered IDs with reviewed valid sequences and explicit display or punctuation rules. | Reconstructed sentence and explanation of the grammar pattern. |
| Email and discussion | Use a task-specific 0–5 holistic practice rubric with separate coaching dimensions. Require evidence spans to support feedback. | Requirement or argument coverage, organization, vocabulary, grammar, and prioritized revision suggestions. |
| Listen and Repeat | Align a local transcript to the reference. Surface verified word differences and uncertain segments. Use audio playback and a rubric for intelligibility. | Reference and attempt audio, time-aligned transcript comparison, and a replayable segment to practice. |
| Interview | Review relevance and elaboration with the prompt and transcript. Use audio evidence for delivery. Score intelligibility, fluency, and language with a task rubric. | Specific utterances or audio timestamps, the rationale for the mark, and a revised response to try. |

Implement original practice descriptors from 0 to 5 for each open task and attach illustrative anchors. Keep rubric dimensions diagnostic. Define how the holistic judgment is made rather than taking an arbitrary average of dimensions. Support both self-marking and a human override with notes. Keep the prior result and the marking method. [ETS speaking scoring guides](https://www.ets.org/pdfs/toefl/speaking-rubrics.pdf) · [ETS writing scoring guides](https://www.ets.org/pdfs/toefl/writing-rubrics.pdf)

### Automated open-response marking

- **Writing:** Pass the prompt, rubric, anchors, and response to a local model. Require structured evidence, criterion notes, a holistic practice mark, confidence or review status, and one next drill. Validate cited quotes against the submitted text and reject invalid or out-of-range output.
- **Speaking:** Use local speech recognition with timestamps plus deterministic audio signals such as clipping, silence, and approximate pause length. Use text evidence for content and grammar, and require an audio-capable evaluator or human listening for pronunciation and intelligibility judgments. A transcript alone cannot support a pronunciation score. Treat ASR uncertainty, noisy recordings, and accent-related recognition errors as review cases.
- **Fallback:** If a model is unavailable, times out, or cannot support a reliable judgment, keep the response and open the in-app rubric, examples, and self-marking view. Label technical failures as unscored. Keep an intentionally blank submission distinct from a failed recording.
- **Traceability:** Save rubric, model, prompt, content, and scoring algorithm versions with every result. Marking is deterministic for objective items and a separately identified practice judgment for other items. Keep manual overrides auditable.

### Readiness and calibration

Start with raw points, accuracy by difficulty and route, task-level rubric marks, timing, and uncertainty. Use reviewed benchmark forms for trend comparisons. Before displaying numeric **estimated** section bands, collect paired evidence from curated benchmark attempts and a suitable external score reference with permission, use separate calibration and validation samples, and publish the method and observed error. If that evidence is unavailable, keep the dashboard's 5.5 goal as a progress target with a skills and benchmark report. Never infer an ETS band by scaling a percent or equating a 0–5 task mark to a 1–6 section score. Display route and form version alongside results.

For internal grader validation, assemble at least 50 held-out human-marked responses per open task type. Use two independent marks and adjudicate material disagreements. Initial engineering thresholds are at least 85% within one rubric point and mean absolute error no greater than 0.6 per task on held-out responses. Report subgroup errors where sample size permits and separately test audio quality, unsupported evidence, and blank responses. Where validation fails, expose evidence and self-marking without a numeric automated grade. These are release checks for the practice grader. Official score reporting remains with ETS.

## 8. Technical design

Proposed stack for the empty repo: a React/TypeScript learner UI, a local Python/FastAPI service, and SQLite for learner state and content indexes. Serve the packaged UI and API on localhost from one process. Use Markdown for lessons and schema-validated JSON for content packs. Keep large release assets and licensed model weights in versioned repository release bundles with checksums. Provide a first-run setup script and a complete offline package option. Pin tool and model versions during implementation after checking redistribution, performance, and platform support. Prefer the Windows CPU path first and record actual setup size and latency before release.

```text
README.md                     Quick start and how to use the platform
IMPLEMENTATION_PLAN.md
apps/web/                     Learner UI and author review queue
services/local_api/           Exam engine, content, marking, generation, storage
content/
  profiles/2026-01-21/        Exam profiles and simulator rules
  handbook/                   In-app reference material
  lessons/                    Task guides and skill lessons
  rubrics/                    Original descriptors and annotated anchors
  packs/                      Content, manifests, text and asset references
  sources/                    ETS references, licenses and review dates
  benchmarks/                 Reserved forms and access metadata
schemas/                      Versioned task and pack definitions
scripts/                      Setup, packaging, authoring and validation
tests/                        Task marking, exam flow, calibration and pack gates
```

### Core records and operations

| Record or operation | Essential fields and behavior |
| --- | --- |
| Exam profile | Effective date, source reference, section and task order, module composition, timing, simulator routing and navigation policy. |
| Task group and item | Stable ID, immutable revision, profile, task, stimulus or audio asset, items, keys/rubrics, skill and difficulty tags, explanation, evidence, review state, provenance, and family IDs. |
| Asset and content pack | Relative paths, checksums, media metadata, rights, dependencies, profile versions, and changelog. Import from a staged directory and activate only when all validations pass. |
| Form and session | Seed, profile and pack versions, ordered group revisions, both branch candidates, actual route, timing snapshot, status, and assist settings. Commit branch selection and submission atomically. |
| Attempt and grade | Session and item IDs, draft or submitted content, elapsed time, aid usage, first-seen status, score and evidence, technical status, proficiency signals, and scoring version. |
| Review queue | Mistake categories, contextual reference links, due date, prior practice signal, difficulty, and the next unseen task for the skill. |
| Generation job | Requested coverage, generator version, seed, progress, accepted and rejected IDs, validation log, resource limits, and cancellation. |

Implement local endpoints for browsing content, assembling and starting a session, saving responses, uploading a recording, finalizing a section, grading, viewing the report, importing a pack, and monitoring generation jobs. Keep scoring data and transcripts out of the exam payload until review. Use idempotent response saving and final submission. Keep media outside the DB with atomic write and cleanup of interrupted uploads. Cache verified assets locally. Protect the loopback service from unsolicited browser requests and validate imported archive paths and asset types. Keep personal responses and audio outside Git, with local export, import, and delete controls.

Support keyboard navigation and keyboard sentence tiles, readable type and contrast, screen-reader labels, flexible layouts, and transcripts in study or review mode. Allow accommodations or replay in configurable practice modes and record the aids used. Test browsers and audio codecs during the first slice, with Windows desktop as the initial target. Model and media tasks run outside the UI request path so study remains responsive during grading or generation.

## 9. Build sequence and exit criteria

| Phase | Work | Exit criteria |
| --- | --- | --- |
| 1. Repo and exam blueprint | Scaffold runtime and setup, formalize versioned profiles and content schemas, seed the source and rights registry from Section 5, audit the exact assets in provider indexes, decide Windows packaging path. | Clean setup starts the local app. Profiles validate all 12 task types and covered adaptive paths with explicit timing. |
| 2. End-to-end vertical slice | Build browse, player, saving, mark and review for at least one group in each section. Confirm local audio playback, mic recording, and storage before bulk authoring. | A learner can read, listen, write, and speak, then reopen all work and receive objective or rubric-based feedback. |
| 3. Complete study curriculum | Add the remaining task renderers, learners' handbook, searchable lessons, examples, review queue, and first diagnostic. Create editorial templates and validators. | All 12 tasks support guided and timed work. Every named subskill is discoverable and maps to at least one lesson and exercise. |
| 4. Section tests and mocks | Implement form builder, routing, exam deadlines, configurable test rules, reserved-form inventory, and dashboards. | Both adaptive routes pass replayable scenarios. Full mocks persist independently from drills with item-level review and transcript gating. |
| 5. Content expansion and local grading | Author toward the release targets. Add local generation, duplicate detection, offline audio creation, automatic feedback, and grading validation. | The validated bank meets quotas and mock capacity. Every bundled third-party asset has recorded permissions and required notices. Automatic marking meets its release checks or exposes an explicit review state and manual feedback for affected tasks. |
| 6. Offline public release | Publish packaged content and verified dependencies, run offline acceptance checks, document updates, and finish backup and recovery testing. | A clean Windows setup can complete the learning loop offline through a full reviewed mock. The learner can keep making new practice without external study websites. |

Begin content production once the Phase 2 data contracts settle. Track inventory per task, difficulty, topic, and reservation class at every phase. The main work drivers are authoring and checking the initial bank, producing usable listening and speaking audio, and validating open-response grading. Keep those visible in milestone reports. A small vertical slice is an engineering milestone. The public release uses the quotas in Section 5.

## 10. Release verification

- [ ] **Coverage:** All 12 tasks and listed practice subskills have offline lessons, runnable drills, and answer or rubric review. Curated open-response work has annotated anchors and every required recording has a matching transcript.
- [ ] **Source catalog:** Verify that all catalog entries have provenance, format status, access and rights fields, and linked local outputs where applicable. Confirm that a clean learner build needs no external sources and includes only approved assets.
- [ ] **Content:** Release contains at least 1,024 approved groups, 2,200 scored interactions, and 12 reserved four-section mocks. Automated checks cover keys, evidence anchors, asset checksums, provenance, and family overlap.
- [ ] **Freshness:** Run a seeded stress test across at least 100 form requests and 20 generation requests covering all 12 task types. Verify blueprint constraints, duplicate detection, reproducibility, and behavior when the unseen pool is depleted.
- [ ] **Exam flow:** Test both routing branches for both adaptive sections, timers at expiry, missing responses, reload and interruption, audio sequencing, mic denial, and late or duplicate submissions.
- [ ] **Marking:** Test objective keys including variants, human-marked anchors, evidence validation, low-confidence results and overrides. Check that the official overall formula works on known examples and that rubric marks and practice evidence are labeled correctly.
- [ ] **Accessibility:** Complete a keyboard-only task of each interaction type. Check captions and transcripts in the intended modes, timer announcements, focus, and readable desktop and narrow layouts.
- [ ] **Offline and recovery:** Start from a clean install, then disconnect network access and complete a mock, a review session, and a local generation job. Restart during grading and import. Export and restore learner data, then verify preserved scores and playable recordings.
- [ ] **Updates:** Install a new content pack over prior attempts, roll through a test profile revision, and verify stable attempt replay, the new content's visibility, and the retirement of superseded content.

The platform is ready when a learner can pick any official task type, learn how it works, practice it with unfamiliar material, receive a supported mark or complete a guided self-mark, and keep studying from the same repository as new material is added.

