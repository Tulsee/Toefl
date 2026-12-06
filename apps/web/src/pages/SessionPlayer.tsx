import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Check, CircleCheck, Clock, CloudOff, Layers, LoaderCircle, Lock, Route, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { Button, ButtonLink, Card, cx, ErrorState, FullPageSpinner, Modal, Notice, SectionIcon } from "../components/ui";
import { api, ApiError } from "../lib/api";
import { sleep } from "../lib/audio";
import { DAILY_TIPS } from "../lib/dailyTips";
import { clock, minutes } from "../lib/format";
import { SECTION, TASK_NAMES } from "../lib/sections";
import type { PartInfo, PublicGroup, PublicItem, RecordingRef, ReviewData, SessionState, SubmitResult, TaskId } from "../lib/types";
import { ReviewGroup } from "../review/ReviewGroup";
import { BuildSentenceTask } from "../tasks/BuildSentenceTask";
import { ClozeTask } from "../tasks/ClozeTask";
import { ListeningTask } from "../tasks/ListeningTask";
import { ReadingTask } from "../tasks/ReadingTask";
import type { TaskProps } from "../tasks/shared";
import { SpeakingTask } from "../tasks/SpeakingTask";
import { WritingTask } from "../tasks/WritingTask";

const RENDERERS: Record<TaskId, (p: TaskProps) => React.ReactNode> = {
  complete_words: ClozeTask,
  daily_life: ReadingTask,
  academic_passage: ReadingTask,
  choose_response: ListeningTask,
  conversation: ListeningTask,
  announcement: ListeningTask,
  academic_talk: ListeningTask,
  build_sentence: BuildSentenceTask,
  email: WritingTask,
  academic_discussion: WritingTask,
  listen_repeat: SpeakingTask,
  interview: SpeakingTask,
};

const DIRECTIONS: Record<TaskId, string> = {
  complete_words: "Fill in the missing letters to complete the text.",
  daily_life: "Read the text and answer the questions.",
  academic_passage: "Read the passage and answer the questions.",
  choose_response: "Listen to the speaker and choose the best response.",
  conversation: "Listen to the conversation, then answer the questions.",
  announcement: "Listen to the announcement, then answer the questions.",
  academic_talk: "Listen to the talk, then answer the questions.",
  build_sentence: "Put the word groups in order to make a correct, natural response.",
  email: "Write an email that does everything in the list.",
  academic_discussion: "Read the discussion and write a post that adds your own view.",
  listen_repeat: "Listen to each sentence and repeat it exactly.",
  interview: "Answer the interviewer's questions as fully as you can.",
};

const SECTION_BRIEF: Record<string, string> = {
  reading: "Read each text carefully. You can move between questions in this part until you submit it.",
  listening: "Each audio plays once. The questions appear when the audio ends, so take notes if you like.",
  writing: "Type your answers. Spell check is off, as on test day.",
  speaking: "Use headphones and a microphone. Recording starts automatically after each tone.",
};

/* ---------------------------------------------------------------- answer saving */
type SaveStatus = "idle" | "saving" | "saved" | "error";

function useSaver(sid: string, onRejected: (err: ApiError) => void) {
  const timers = useRef(new Map<string, { value: unknown; timer: number }>());
  const inflight = useRef(new Set<Promise<unknown>>());
  const lastSeq = useRef(new Map<string, number>());
  const [status, setStatus] = useState<SaveStatus>("idle");
  const failures = useRef(0);

  const body = useCallback((key: string, value: unknown) => {
    const seq = Math.max(Date.now(), (lastSeq.current.get(key) ?? 0) + 1);
    lastSeq.current.set(key, seq);
    return { item_key: key, value, request_id: crypto.randomUUID(), seq };
  }, []);

  const send = useCallback(
    (key: string, value: unknown) => {
      const payload = body(key, value);
      setStatus("saving");
      const p = (async () => {
        for (let attempt = 0; ; attempt++) {
          try {
            await api.put(`/sessions/${sid}/responses`, payload);
            failures.current = 0;
            return;
          } catch (err) {
            if (err instanceof ApiError && err.status >= 400 && err.status < 500) {
              onRejected(err);
              return;
            }
            failures.current += 1;
            setStatus("error");
            if (attempt >= 6) return;
            await sleep(Math.min(8000, 600 * 2 ** attempt));
          }
        }
      })();
      inflight.current.add(p);
      void p.finally(() => {
        inflight.current.delete(p);
        if (!inflight.current.size && !timers.current.size) setStatus(failures.current ? "error" : "saved");
      });
      return p;
    },
    [sid, body, onRejected],
  );

  const save = useCallback(
    (key: string, value: unknown, delay: number) => {
      const pending = timers.current.get(key);
      if (pending) clearTimeout(pending.timer);
      if (delay <= 0) {
        timers.current.delete(key);
        void send(key, value);
        return;
      }
      setStatus("saving");
      const timer = window.setTimeout(() => {
        timers.current.delete(key);
        void send(key, value);
      }, delay);
      timers.current.set(key, { value, timer });
    },
    [send],
  );

  const flush = useCallback(async () => {
    for (const [key, { value, timer }] of timers.current) {
      clearTimeout(timer);
      timers.current.delete(key);
      void send(key, value);
    }
    await Promise.allSettled([...inflight.current]);
  }, [send]);

  // Last-chance save when the tab closes with typing still pending.
  useEffect(() => {
    const onUnload = () => {
      for (const [key, { value, timer }] of timers.current) {
        clearTimeout(timer);
        void fetch(`/api/sessions/${sid}/responses`, {
          method: "PUT",
          keepalive: true,
          headers: { "Content-Type": "application/json", "X-Bandwise": "1" },
          body: JSON.stringify(body(key, value)),
        });
      }
      timers.current.clear();
    };
    window.addEventListener("pagehide", onUnload);
    return () => {
      window.removeEventListener("pagehide", onUnload);
      onUnload();
    };
  }, [sid, body]);

  return { save, flush, status };
}

function useCountdown(deadline: string | null, offsetMs: number): number | null {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!deadline) return;
    const t = window.setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(t);
  }, [deadline]);
  return deadline ? Date.parse(deadline) - (now + offsetMs) : null;
}

function isAnswered(item: PublicItem, value: unknown, rec?: RecordingRef): boolean {
  switch (item.kind) {
    case "choice":
      return typeof value === "string" && value !== "";
    case "blank":
    case "essay":
      return typeof value === "string" && value.trim() !== "";
    case "order":
      return Array.isArray(value) && value.length === (item.chunks?.length ?? 0);
    case "speech":
      return !!rec;
  }
}

/* ---------------------------------------------------------------- page */
export function SessionPlayer() {
  const { sid = "" } = useParams();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const q = useQuery({
    queryKey: ["session", sid],
    queryFn: async () => {
      const t0 = Date.now();
      const s = await api.get<SessionState>(`/sessions/${sid}`);
      return { ...s, offset: Date.parse(s.server_now) - (t0 + Date.now()) / 2 };
    },
    staleTime: Infinity,
    refetchOnWindowFocus: false,
    retry: 1,
  });
  const [feedbackIdx, setFeedbackIdx] = useState<number | null>(null);

  const state = q.data;

  useEffect(() => {
    if (state?.status === "submitted" && feedbackIdx === null) navigate(`/review/${sid}`, { replace: true });
  }, [state?.status, feedbackIdx, navigate, sid]);

  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !state)
    return <ErrorState title="This session couldn't be opened" message={(q.error as Error)?.message} action={<ButtonLink to="/">Go home</ButtonLink>} />;
  if (state.status === "abandoned")
    return <ErrorState title="This session was discarded" message="Start a new one from the Practice page." action={<ButtonLink to="/practice">Practice</ButtonLink>} />;

  const refresh = () => qc.invalidateQueries({ queryKey: ["session", sid] });

  if (feedbackIdx !== null) {
    return (
      <GuidedFeedback
        sid={sid}
        state={state}
        idx={feedbackIdx}
        onContinue={() => {
          setFeedbackIdx(null);
          if (state.status === "submitted") navigate(`/review/${sid}`, { replace: true });
        }}
      />
    );
  }
  if (state.status === "submitted") return <FullPageSpinner />;

  const part = state.parts[state.current_part];
  if (!part) return <FullPageSpinner />;

  if (part.status === "pending" || !state.active) {
    return <PartIntro state={state} part={part} onStarted={refresh} />;
  }

  return (
    <ActivePart
      key={`${sid}:${state.active.idx}`}
      state={state}
      offset={state.offset}
      onSubmitted={(res) => {
        void qc.invalidateQueries({ queryKey: ["dashboard"] });
        void qc.invalidateQueries({ queryKey: ["review", sid] });
        if (state.mode === "guided") setFeedbackIdx(part.idx);
        void refresh();
        if (res.session_status === "submitted" && state.mode !== "guided") navigate(`/review/${sid}`, { replace: true });
      }}
      onRejected={refresh}
    />
  );
}

/* ---------------------------------------------------------------- chrome */
function TopBar({ state, part, right, onExit }: { state: SessionState; part: PartInfo; right?: React.ReactNode; onExit: () => void }) {
  const sec = SECTION[part.section];
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className={cx("h-1", sec.bar)} />
      <div className="mx-auto flex h-16 max-w-7xl items-center gap-4 px-4 sm:px-6">
        <button onClick={onExit} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900" aria-label="Exit session">
          <X className="size-5" />
        </button>
        <SectionIcon section={part.section} size="sm" />
        <div className="min-w-0 flex-1">
          <div className="truncate text-sm font-semibold text-slate-900">{part.label}</div>
          <div className="truncate text-xs text-slate-500">
            {state.kind === "daily" ? state.title : state.kind === "drill"
              ? state.mode === "guided"
                ? "Practice mode · answers explained after each set"
                : "Test mode · timed"
              : `${state.title} · Part ${part.idx + 1} of ${state.parts.length}`}
          </div>
        </div>
        {right}
      </div>
    </header>
  );
}

function ExitModal({ open, onClose, state, sid }: { open: boolean; onClose: () => void; state: SessionState; sid: string }) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const timed = state.mode === "timed" && state.kind !== "daily";
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Leave this session?"
      footer={
        <>
          <Button
            variant="ghost"
            loading={busy}
            onClick={async () => {
              setBusy(true);
              await api.post(`/sessions/${sid}/discard`).catch(() => undefined);
              void qc.invalidateQueries({ queryKey: ["dashboard"] });
              navigate(state.kind === "daily" ? "/" : "/practice");
            }}
          >
            Discard
          </Button>
          <Button onClick={() => navigate("/")}>Save and leave</Button>
        </>
      }
    >
      Your answers are saved. You can continue from the home page.
      {timed && <Notice tone="warn" className="mt-3">The timer keeps running while you are away. When it ends, the part is submitted automatically.</Notice>}
    </Modal>
  );
}

/* ---------------------------------------------------------------- part intro */
function PartIntro({ state, part, onStarted }: { state: SessionState; part: PartInfo; onStarted: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [exit, setExit] = useState(false);
  const guided = state.mode === "guided";
  const startedOnce = useRef(false);

  const start = useCallback(async () => {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/sessions/${state.id}/parts/${part.idx}/start`);
      onStarted();
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }, [state.id, part.idx, onStarted]);

  // Untimed practice needs no ceremony: open the next item straight away.
  useEffect(() => {
    if (guided && part.status === "pending" && !startedOnce.current) {
      startedOnce.current = true;
      void start();
    }
  }, [guided, part.status, start]);

  if (guided) return error ? <ErrorState title="Couldn't open the next item" message={error} action={<Button onClick={start}>Try again</Button>} /> : <FullPageSpinner />;

  const sec = SECTION[part.section];
  const previous = part.idx > 0 ? state.parts[part.idx - 1] : null;
  const multi = state.parts.length > 1;

  return (
    <div className="min-h-screen bg-slate-50">
      <TopBar state={state} part={part} onExit={() => setExit(true)} />
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        {previous?.status === "submitted" && (
          <div className="mb-6 flex animate-fade-in items-center gap-2.5 rounded-xl bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800 ring-1 ring-emerald-200">
            <CircleCheck className="size-5" /> {previous.label} submitted{previous.result?.expired ? " (time ran out)" : ""}.
          </div>
        )}
        <Card className="overflow-hidden">
          <div className={cx("px-6 py-7 sm:px-8", sec.soft)}>
            <div className="flex items-center gap-4">
              <SectionIcon section={part.section} size="lg" />
              <div>
                {multi && <div className="text-xs font-semibold tracking-wider text-slate-500 uppercase">Part {part.idx + 1} of {state.parts.length}</div>}
                <h1 className="text-2xl font-bold tracking-tight text-slate-900">{part.label}</h1>
              </div>
            </div>
          </div>
          <div className="space-y-5 px-6 py-6 sm:px-8">
            <div className="grid gap-3 sm:grid-cols-3">
              <Fact icon={<Clock className="size-4" />} label="Time" value={part.time_limit_s ? minutes(part.time_limit_s) : part.module === "stage2" ? "Set by Module 1" : "Untimed"} />
              <Fact icon={<Layers className="size-4" />} label="Question sets" value={String(part.group_count)} />
              <Fact
                icon={<Route className="size-4" />}
                label="Format"
                value={part.module === "routing" ? "Adaptive: Module 1" : part.module === "stage2" ? "Adaptive: Module 2" : "Fixed"}
              />
            </div>
            <p className="text-[15px] leading-7 text-slate-600">{SECTION_BRIEF[part.section]}</p>
            {part.module === "routing" && (
              <Notice tone="info">Your result in this module decides whether Module 2 is the easier or harder version, as in the real test.</Notice>
            )}
            <Notice tone="warn">
              The timer starts when you press Start and keeps running if you leave. You can't change answers after you submit this part.
            </Notice>
            {error && <Notice tone="error">{error}</Notice>}
            <div className="flex flex-wrap gap-3 pt-1">
              <Button size="lg" onClick={start} loading={busy}>
                Start {part.label.split("·").pop()?.trim()}
                <ArrowRight className="size-4" />
              </Button>
            </div>
          </div>
        </Card>

        {multi && (
          <div className="mt-8">
            <div className="mb-3 text-xs font-semibold tracking-wider text-slate-500 uppercase">Test outline</div>
            <ol className="space-y-2">
              {state.parts.map((p) => (
                <li key={p.idx} className={cx("flex items-center gap-3 rounded-xl px-4 py-2.5 text-sm", p.idx === part.idx ? "bg-white font-semibold text-slate-900 shadow-sm ring-1 ring-slate-200" : "text-slate-500")}>
                  <span
                    className={cx(
                      "grid size-6 place-items-center rounded-full text-[11px] font-bold",
                      p.status === "submitted" ? "bg-emerald-500 text-white" : p.idx === part.idx ? "bg-slate-900 text-white" : "bg-slate-200 text-slate-500",
                    )}
                  >
                    {p.status === "submitted" ? <Check className="size-3.5" /> : p.idx + 1}
                  </span>
                  <span className={cx("size-2 rounded-full", SECTION[p.section].bar)} />
                  <span className="flex-1">{p.label}</span>
                  <span className="text-xs text-slate-400">{p.time_limit_s ? minutes(p.time_limit_s) : p.module === "stage2" ? "adaptive" : ""}</span>
                </li>
              ))}
            </ol>
          </div>
        )}
      </main>
      <ExitModal open={exit} onClose={() => setExit(false)} state={state} sid={state.id} />
    </div>
  );
}

function Fact({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="rounded-xl bg-slate-50 px-4 py-3">
      <div className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
        {icon} {label}
      </div>
      <div className="mt-0.5 font-semibold text-slate-900">{value}</div>
    </div>
  );
}

/* ---------------------------------------------------------------- active part */
function Timer({ ms }: { ms: number }) {
  const low = ms < 60_000;
  const critical = ms < 15_000;
  return (
    <div
      className={cx(
        "flex items-center gap-1.5 rounded-xl px-3 py-1.5 font-mono text-[15px] font-semibold tabular-nums transition-colors",
        critical ? "animate-pulse bg-rose-600 text-white" : low ? "bg-amber-100 text-amber-900" : "bg-slate-100 text-slate-900",
      )}
      role="timer"
      aria-label={`Part time remaining ${clock(ms)}`}
      title="Part time remaining"
    >
      <Clock className="size-4" /> {clock(ms)}
    </div>
  );
}

function SaveBadge({ status }: { status: SaveStatus }) {
  if (status === "idle") return null;
  return (
    <span className={cx("hidden items-center gap-1.5 text-xs font-medium sm:inline-flex", status === "error" ? "text-amber-600" : "text-slate-400")} aria-live="polite">
      {status === "saving" && <LoaderCircle className="size-3.5 animate-spin" />}
      {status === "saved" && <Check className="size-3.5" />}
      {status === "error" && <CloudOff className="size-3.5" />}
      {status === "saving" ? "Saving…" : status === "saved" ? "Saved" : "Retrying save…"}
    </span>
  );
}

function ActivePart({
  state,
  offset,
  onSubmitted,
  onRejected,
}: {
  state: SessionState & { offset: number };
  offset: number;
  onSubmitted: (r: SubmitResult) => void;
  onRejected: () => void;
}) {
  const active = state.active!;
  const part = state.parts[active.idx];
  const groups = active.groups;
  const sid = state.id;
  const guided = state.mode === "guided";
  const navKey = `nav:${sid}:${active.idx}`;

  const [responses, setResponses] = useState<Record<string, unknown>>(active.responses);
  const [recordings, setRecordings] = useState<Record<string, RecordingRef>>(active.recordings);
  const [gi, setGi] = useState(() => Math.min(Number(sessionStorage.getItem(navKey) ?? 0) || 0, groups.length - 1));
  const [confirm, setConfirm] = useState(false);
  const [exit, setExit] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submitted = useRef(false);

  const onReject = useCallback(
    (err: ApiError) => {
      if (err.status === 409) onRejected();
    },
    [onRejected],
  );
  const saver = useSaver(sid, onReject);
  const remaining = useCountdown(part.deadline, offset);

  useEffect(() => {
    sessionStorage.setItem(navKey, String(gi));
  }, [navKey, gi]);
  useEffect(() => {
    // Braces matter: newer browsers return a Promise from scrollTo, which React would treat as a cleanup.
    window.scrollTo({ top: 0 });
  }, [gi]);

  const submit = useCallback(async () => {
    if (submitted.current) return;
    submitted.current = true;
    setSubmitting(true);
    setError(null);
    try {
      await saver.flush();
      const res = await api.post<SubmitResult>(`/sessions/${sid}/parts/${active.idx}/submit`);
      sessionStorage.removeItem(navKey);
      onSubmitted(res);
    } catch (err) {
      submitted.current = false;
      setSubmitting(false);
      setError((err as Error).message);
    }
  }, [saver, sid, active.idx, navKey, onSubmitted]);

  // Time is up: submit what has been saved.
  useEffect(() => {
    if (remaining !== null && remaining <= 0) void submit();
  }, [remaining, submit]);

  const group = groups[gi];
  const unanswered = useMemo(() => {
    let n = 0;
    for (const g of groups)
      for (const item of g.items) if (!isAnswered(item, responses[`${g.id}:${item.id}`], recordings[`${g.id}:${item.id}`])) n++;
    return n;
  }, [groups, responses, recordings]);

  const props = (g: PublicGroup): TaskProps => ({
    sessionId: sid,
    group: g,
    mode: state.mode,
    pauseTimers: confirm || exit || submitting,
    get: (itemId) => responses[`${g.id}:${itemId}`],
    set: (itemId, value) => {
      const key = `${g.id}:${itemId}`;
      setResponses((r) => ({ ...r, [key]: value }));
      const item = g.items.find((i) => i.id === itemId);
      saver.save(key, value, item?.kind === "essay" || item?.kind === "blank" ? 700 : 0);
    },
    recordings: Object.fromEntries(Object.entries(recordings).filter(([k]) => k.startsWith(`${g.id}:`)).map(([k, v]) => [k.split(":")[1], v])),
    onRecorded: (itemId, rec) => setRecordings((r) => ({ ...r, [`${g.id}:${itemId}`]: rec })),
    markIssue: (itemId, issue) => saver.save(`${g.id}:${itemId}`, { issue }, 0),
  });

  const Renderer = RENDERERS[group.task];
  const last = gi === groups.length - 1;
  const finalPart = state.current_part === state.parts.length - 1;
  const dailyTip = guided && state.daily_skill ? DAILY_TIPS[state.daily_skill] : null;
  const submitLabel = guided ? "Check answers" : !finalPart ? "Submit part" : state.kind === "daily" ? "Finish skill check" : state.kind === "drill" ? "Finish" : "Finish test";

  return (
    <div className="min-h-screen bg-slate-50 pb-28">
      <TopBar
        state={state}
        part={part}
        onExit={() => setExit(true)}
        right={
          <div className="flex items-center gap-3">
            <SaveBadge status={saver.status} />
            {remaining !== null && <Timer ms={remaining} />}
          </div>
        }
      />

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-8">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className={cx("text-xs font-semibold tracking-wider uppercase", SECTION[group.section].text)}>{TASK_NAMES[group.task]}</div>
            {(group.origin === "template" || group.origin === "generated") && group.review_state !== "reviewed" && (
              <p className="mt-1 text-xs font-semibold text-amber-800">Generated practice draft</p>
            )}
            <p className="mt-0.5 text-[15px] font-medium text-slate-700">{DIRECTIONS[group.task]}</p>
          </div>
          {groups.length > 1 && (
            <div className="flex flex-wrap gap-1.5" aria-label="Question sets">
              {groups.map((g, i) => {
                const done = g.items.every((it) => isAnswered(it, responses[`${g.id}:${it.id}`], recordings[`${g.id}:${it.id}`]));
                return (
                  <button
                    key={g.id}
                    onClick={() => setGi(i)}
                    aria-current={i === gi}
                    aria-label={`Set ${i + 1}${done ? ", answered" : ""}`}
                    className={cx(
                      "grid size-8 place-items-center rounded-lg text-xs font-semibold transition",
                      i === gi ? "bg-slate-900 text-white" : done ? "bg-white text-slate-700 ring-1 ring-slate-300" : "bg-white text-slate-400 ring-1 ring-slate-200 hover:ring-slate-300",
                    )}
                  >
                    {done && i !== gi ? <Check className="size-3.5" /> : i + 1}
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {dailyTip && <Notice tone="info" className="mb-5">{dailyTip}</Notice>}
        <div key={group.id} className="animate-fade-in">
          <Renderer {...props(group)} />
        </div>
        {error && <Notice tone="error" className="mx-auto mt-6 max-w-xl">{error}</Notice>}
      </main>

      <footer className="fixed inset-x-0 bottom-0 z-30 border-t border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-20 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6">
          <Button variant="secondary" onClick={() => setGi((i) => i - 1)} disabled={gi === 0}>
            <ArrowLeft className="size-4" /> Back
          </Button>
          <div className="hidden text-sm text-slate-500 sm:block">
            {unanswered === 0 ? (
              <span className="inline-flex items-center gap-1.5 font-medium text-emerald-600">
                <CircleCheck className="size-4" /> Everything answered
              </span>
            ) : (
              <>
                <span className="font-semibold text-slate-700 tabular-nums">{unanswered}</span> unanswered
              </>
            )}
          </div>
          {last ? (
            <Button onClick={() => (unanswered > 0 || !guided ? setConfirm(true) : submit())} loading={submitting} variant={guided ? "brand" : "primary"}>
              {submitLabel} {!guided && <Lock className="size-4" />}
            </Button>
          ) : (
            <Button onClick={() => setGi((i) => i + 1)}>
              Next <ArrowRight className="size-4" />
            </Button>
          )}
        </div>
      </footer>

      <Modal
        open={confirm}
        onClose={() => setConfirm(false)}
        title={guided ? "Check your answers now?" : `Submit ${part.label}?`}
        footer={
          <>
            <Button variant="secondary" onClick={() => setConfirm(false)}>
              Keep working
            </Button>
            <Button
              loading={submitting}
              onClick={() => {
                setConfirm(false);
                void submit();
              }}
            >
              {submitLabel}
            </Button>
          </>
        }
      >
        {unanswered > 0 ? (
          <p>
            You have <strong>{unanswered}</strong> unanswered {unanswered === 1 ? "question" : "questions"}. Unanswered questions are marked wrong.
          </p>
        ) : (
          <p>All questions are answered.</p>
        )}
        {!guided && <p className="mt-2">After you submit, you can't return to this part.</p>}
      </Modal>
      <ExitModal open={exit} onClose={() => setExit(false)} state={state} sid={sid} />
    </div>
  );
}

/* ---------------------------------------------------------------- guided feedback */
function GuidedFeedback({ sid, state, idx, onContinue }: { sid: string; state: SessionState; idx: number; onContinue: () => void }) {
  const q = useQuery({ queryKey: ["review", sid], queryFn: () => api.get<ReviewData>(`/sessions/${sid}/review`) });
  const part = q.data?.parts.find((p) => p.idx === idx);
  const info = state.parts[idx];
  const [exit, setExit] = useState(false);
  const finished = state.status === "submitted";
  const result = part?.result;
  const objective = result && result.total > 0;
  const allRight = objective && result.correct === result.total;

  return (
    <div className="min-h-screen bg-slate-50 pb-28">
      <TopBar state={state} part={info} onExit={() => setExit(true)} />
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 sm:py-8">
        {!part ? (
          <FullPageSpinner />
        ) : (
          <div className="animate-fade-in space-y-6">
            <div className={cx("flex flex-wrap items-center gap-4 rounded-2xl px-6 py-5", objective ? (allRight ? "bg-emerald-50 ring-1 ring-emerald-200" : "bg-white ring-1 ring-slate-200") : "bg-indigo-50 ring-1 ring-indigo-200")}>
              {objective ? (
                <>
                  <div className={cx("grid size-14 place-items-center rounded-2xl text-xl font-bold tabular-nums", allRight ? "bg-emerald-500 text-white" : "bg-slate-900 text-white")}>
                    {result.correct}/{result.total}
                  </div>
                  <div>
                    <div className="text-lg font-semibold text-slate-900">{allRight ? "All correct. Nicely done!" : result.correct / result.total >= 0.6 ? "Good work. Review the ones you missed." : "Let's look at what went wrong."}</div>
                    <div className="text-sm text-slate-500">Read each explanation, then continue.</div>
                  </div>
                </>
              ) : (
                <div>
                  <div className="text-lg font-semibold text-slate-900">Now mark your response</div>
                  <div className="text-sm text-slate-600">Compare it with the samples, then choose the rubric level that fits best.</div>
                </div>
              )}
            </div>
            {part.groups.map((g) => (
              <ReviewGroup key={g.id} group={g} sessionId={sid} />
            ))}
          </div>
        )}
      </main>
      <footer className="fixed inset-x-0 bottom-0 z-30 border-t border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-20 max-w-7xl items-center justify-end gap-3 px-4 sm:px-6">
          <span className="mr-auto text-sm text-slate-500">
            {state.parts.length > 1 && `${Math.min(idx + 1, state.parts.length)} of ${state.parts.length} done`}
          </span>
          <Button size="lg" onClick={onContinue}>
            {finished ? "See summary" : "Next"} <ArrowRight className="size-4" />
          </Button>
        </div>
      </footer>
      <ExitModal open={exit} onClose={() => setExit(false)} state={state} sid={sid} />
    </div>
  );
}
