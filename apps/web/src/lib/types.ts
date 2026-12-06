export type SectionId = "reading" | "listening" | "writing" | "speaking";
export type TaskId =
  | "complete_words"
  | "daily_life"
  | "academic_passage"
  | "choose_response"
  | "conversation"
  | "announcement"
  | "academic_talk"
  | "build_sentence"
  | "email"
  | "academic_discussion"
  | "listen_repeat"
  | "interview";
export type Mode = "guided" | "timed";
export type Voice = "female" | "male";

export interface TaskInfo {
  id: TaskId;
  section: SectionId;
  name: string;
  short: string;
  skills: string[];
  kind: "objective" | "open";
}

export interface SectionInfo {
  id: SectionId;
  name: string;
  max_items: number;
  max_minutes: number;
  adaptive: boolean;
  summary: string;
}

export interface Settings {
  name: string;
  goal_overall: number;
  exam_date: string | null;
  section_minimums: Partial<Record<SectionId, number | null>>;
  onboarded: boolean;
}

export interface Bootstrap {
  app: { name: string; version: string };
  profile: {
    id: string;
    name: string;
    effective_date: string;
    verified: string;
    sections: SectionInfo[];
    tasks: TaskInfo[];
  };
  settings: Settings;
  content: { groups: number; packs: number };
}

export interface Option {
  id: string;
  text: string;
}
export interface AudioRef {
  url: string;
  duration_ms?: number;
}
export interface TtsLine {
  speaker: string;
  voice: Voice;
  text: string;
}
export interface RecordingRef {
  id: string;
  url: string;
  mime: string;
  duration_ms: number | null;
}

export interface PublicItem {
  id: string;
  kind: "choice" | "blank" | "order" | "essay" | "speech";
  prompt?: string;
  options?: Option[];
  chunks?: { id: string; text: string }[];
  end?: string;
  seconds?: number;
  audio?: AudioRef | null;
  tts?: string | null;
  text?: string | null;
  tip?: string | null;
}

export interface PublicGroup {
  id: string;
  revision: number;
  task: TaskId;
  section: SectionId;
  title: string;
  topic: string;
  level: string;
  subskills: string[];
  review_state: string;
  origin: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  stimulus: any;
  items: PublicItem[];
}

export interface PartResult {
  correct: number;
  total: number;
  open_items: number;
  expired?: boolean;
}

export interface PartInfo {
  idx: number;
  section: SectionId;
  label: string;
  module: "drill" | "linear" | "routing" | "stage2";
  status: "pending" | "active" | "submitted";
  time_limit_s: number | null;
  started_at: string | null;
  deadline: string | null;
  submitted_at: string | null;
  group_count: number;
  route: "lower" | "upper" | null;
  result: PartResult | null;
}

export interface SessionState {
  id: string;
  kind: "drill" | "section" | "diagnostic" | "mock" | "practice_mock" | "daily";
  mode: Mode;
  title: string;
  task: TaskId | null;
  daily_skill?: string;
  section: SectionId | null;
  status: "active" | "submitted" | "abandoned";
  current_part: number;
  created_at: string;
  completed_at: string | null;
  server_now: string;
  parts: PartInfo[];
  active: {
    idx: number;
    groups: PublicGroup[];
    responses: Record<string, unknown>;
    recordings: Record<string, RecordingRef>;
  } | null;
}

export interface GradeEntry {
  score: number;
  max_score: number;
  correct: boolean | null;
  first_seen: boolean;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  detail: any;
  updated_at: string;
}

export interface Rubric {
  id: string;
  title: string;
  scale: number;
  how_to_judge: string;
  dimensions: string[];
  levels: { score: number; label: string; descriptor: string }[];
}

/** Complete group record released after submission. */
export interface ReviewGroupData {
  id: string;
  task: TaskId;
  section: SectionId;
  title: string;
  topic: string;
  level: string;
  review_state: string;
  provenance: { origin: string; author: string; created: string };
  pack_id: string;
  item_ids: string[];
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  stimulus: any;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  items?: any[];
  explanations?: string[];
  segments?: { type: "text" | "blank"; text?: string; id?: string; prefix?: string; length?: number }[];
  blanks?: { id: string; prefix: string; answers: string[]; word: string }[];
  samples?: { level: number; text: string; commentary: string; item_id?: string | null }[];
  audio?: AudioRef | null;
  timing?: { line: number; start_ms: number; end_ms: number }[] | null;
  item_audio?: Record<string, AudioRef | null>;
  rubric?: Rubric;
  responses: Record<string, unknown>;
  grades: Record<string, { auto?: GradeEntry; self?: GradeEntry }>;
  recordings: Record<string, RecordingRef>;
}

export interface PartReview {
  idx: number;
  label: string;
  section: SectionId;
  module: string;
  route: "lower" | "upper" | null;
  result: PartResult | null;
  groups: ReviewGroupData[];
}

export interface SessionSummary {
  id: string;
  kind: SessionState["kind"];
  mode: Mode;
  title: string;
  task: TaskId | null;
  section: SectionId | null;
  form_id: string | null;
  status: SessionState["status"];
  created_at: string;
  completed_at: string | null;
  correct: number;
  total: number;
  open_items: number;
  self_marked: number;
  sections: SectionId[];
  parts_total: number;
  parts_done: number;
}

export interface ReviewData {
  session: SessionSummary;
  parts: PartReview[];
  summary: {
    sections: { section: SectionId; correct: number; total: number }[];
    tasks: {
      task: TaskId;
      section: SectionId;
      correct: number;
      total: number;
      self_total: number;
      self_max: number;
      self_count: number;
      open_items: number;
    }[];
    open_total: number;
    open_marked: number;
  };
}

export interface SubmitResult {
  result: PartResult;
  session_status: SessionState["status"];
  current_part: number;
  feedback: PartReview | null;
}

export interface TaskStats {
  task: TaskId;
  section: SectionId;
  name: string;
  kind: "objective" | "open";
  attempted: number;
  correct: number;
  accuracy: number | null;
  recent_accuracy: number | null;
  first_seen_accuracy: number | null;
  self_count: number;
  self_avg: number | null;
  self_scale: number | null;
  sessions: number;
  last_practised: string | null;
  available: number;
  unseen: number;
}

interface DailyFocus {
  task: TaskId;
  section: "reading" | "listening";
  skill: string;
  label: string;
}

interface PracticeScore {
  correct: number;
  total: number;
}

export interface DailyPracticePlan {
  status: "ready" | "active" | "completed" | "waiting" | "unavailable";
  focus: DailyFocus | null;
  check: boolean;
  session_id: string | null;
  next_due: string | null;
  evidence: {
    focus: DailyFocus;
    latest: PracticeScore;
    checks: PracticeScore[];
    timed_sections: PracticeScore[];
    next_due: string | null;
  } | null;
}

export interface Dashboard {
  settings: Settings;
  daily_practice: DailyPracticePlan;
  totals: {
    questions: number;
    accuracy: number | null;
    recent_accuracy: number | null;
    sessions_completed: number;
    streak_days: number;
  };
  tasks: TaskStats[];
  sections: {
    section: SectionId;
    name: string;
    attempted: number;
    accuracy: number | null;
    self_ratio: number | null;
    practised_tasks: number;
    task_count: number;
  }[];
  recommendations: { task: TaskId; section: SectionId; name: string; reason: string; unseen: number }[];
  active_sessions: SessionSummary[];
  recent_sessions: SessionSummary[];
  evidence: {
    diagnostic: SessionSummary | null;
    mocks_completed: number;
    mocks_required: number;
    timed_sections: Partial<Record<SectionId, number>>;
  };
}

export interface TestForm {
  id: string;
  kind: "diagnostic" | "mock";
  title: string;
  description: string;
  reviewed: boolean;
  practice_only: boolean;
  estimated_minutes: number | null;
  adaptive: boolean;
  parts: { section: SectionId; label: string; module: string }[];
  completed: number;
  active_session_id: string | null;
  last_session_id: string | null;
}

export interface LessonMeta {
  slug: string;
  kind: "handbook" | "task";
  title: string;
  summary: string;
  task?: TaskId;
  section?: SectionId;
}

export type StudyLevel = "B1" | "B2" | "C1" | "C2";

export interface StudyWord {
  id: string;
  word: string;
  pos: string;
  level: StudyLevel;
  meaning: string;
  example: string;
  synonyms: string[];
  antonyms: string[];
  forms: string[];
  note?: string;
}

export interface StudyTheme {
  id: string;
  title: string;
  description: string;
  words: StudyWord[];
}

export interface GrammarRule {
  rule: string;
  pattern?: string;
  examples: string[];
}

export interface GrammarConfusion {
  wrong: string;
  right: string;
  why: string;
}

export interface GrammarTopic {
  id: string;
  title: string;
  level: StudyLevel;
  summary: string;
  practice?: { task: TaskId; skill?: string };
  rules: GrammarRule[];
  confusions: GrammarConfusion[];
  remember: string;
}

export interface GrammarCategory {
  id: string;
  title: string;
  description: string;
  topics: GrammarTopic[];
}
