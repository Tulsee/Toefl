import { Check, CircleCheck, Headphones, Lightbulb, Mic, RotateCcw, Square, Volume2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button, Card, cx } from "../components/ui";
import { api, ApiError } from "../lib/api";
import { beep, playPrompt, sleep } from "../lib/audio";
import { clock } from "../lib/format";
import { micErrorMessage, useRecorder, type Recording } from "../lib/useRecorder";
import type { RecordingRef, Voice } from "../lib/types";
import type { TaskProps } from "./shared";

type Step = "prompt" | "beep" | "record" | "upload" | "review" | "error";

function Ring({ ratio, children, tone }: { ratio: number; children: React.ReactNode; tone: "rose" | "emerald" | "slate" }) {
  const r = 54;
  const c = 2 * Math.PI * r;
  const stroke = { rose: "stroke-rose-500", emerald: "stroke-speaking-500", slate: "stroke-slate-300" }[tone];
  return (
    <div className="relative grid size-36 place-items-center">
      <svg viewBox="0 0 120 120" className="absolute inset-0 -rotate-90" aria-hidden>
        <circle cx="60" cy="60" r={r} className="fill-none stroke-slate-100" strokeWidth="8" />
        <circle
          cx="60"
          cy="60"
          r={r}
          className={cx("fill-none transition-[stroke-dashoffset] duration-100", stroke)}
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={c}
          strokeDashoffset={c * (1 - Math.max(0, Math.min(1, ratio)))}
        />
      </svg>
      <div className="relative text-center">{children}</div>
    </div>
  );
}

function LevelMeter({ level }: { level: number }) {
  return (
    <div className="flex h-8 items-center justify-center gap-1" aria-hidden>
      {Array.from({ length: 21 }).map((_, i) => {
        const centre = 1 - Math.abs(i - 10) / 10;
        const h = 12 + Math.min(1, level * 1.4) * centre * 88;
        return <span key={i} className="w-1 rounded-full bg-rose-400 transition-[height] duration-75" style={{ height: `${h}%` }} />;
      })}
    </div>
  );
}

export function SpeakingTask({ sessionId, group, mode, recordings, onRecorded, markIssue }: TaskProps) {
  const st = group.stimulus as { scenario: string; voice: Voice; intro: string };
  const isInterview = group.task === "interview";
  const items = group.items;
  const guided = mode === "guided";
  const rec = useRecorder();

  const firstUndone = items.findIndex((i) => !recordings[i.id]);
  const [phase, setPhase] = useState<"intro" | "running" | "done">(firstUndone === -1 ? "done" : "intro");
  const [index, setIndex] = useState(firstUndone === -1 ? 0 : firstUndone);
  const [step, setStep] = useState<Step>("prompt");
  const [remaining, setRemaining] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [uploadFailed, setUploadFailed] = useState<Record<string, boolean>>({});
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  const item = items[index];

  const upload = async (itemId: string, r: Recording): Promise<boolean> => {
    const ext = r.mime.includes("ogg") ? "ogg" : r.mime.includes("mp4") ? "m4a" : "webm";
    for (let attempt = 0; attempt < 3; attempt++) {
      const fd = new FormData();
      fd.append("item_key", `${group.id}:${itemId}`);
      fd.append("duration_ms", String(Math.round(r.durationMs)));
      fd.append("file", new File([r.blob], `${itemId}.${ext}`, { type: r.mime }));
      try {
        const ref = await api.post<RecordingRef>(`/sessions/${sessionId}/recordings`, fd);
        onRecorded(itemId, ref);
        return true;
      } catch (err) {
        if (err instanceof ApiError && err.status >= 400 && err.status < 500) break;
        await sleep(800 * (attempt + 1));
      }
    }
    return false;
  };

  const advance = (i: number) => {
    const next = items.findIndex((it, k) => k > i && (guided || !recordings[it.id]));
    if (next === -1) {
      setPhase("done");
      rec.release();
    } else {
      void runItem(next);
    }
  };

  const runItem = async (i: number) => {
    abortRef.current?.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    const it = items[i];
    setPhase("running");
    setIndex(i);
    setError(null);
    try {
      await rec.ensure();
    } catch (err) {
      setStep("error");
      setError(micErrorMessage(err));
      return;
    }
    setStep("prompt");
    try {
      await playPrompt(it.audio, it.tts ? [{ voice: st.voice, text: it.tts }] : null, ac.signal);
    } catch {
      /* if the prompt cannot play we still record, so the timing stays fair */
    }
    if (ac.signal.aborted) return;
    setStep("beep");
    await beep();
    if (ac.signal.aborted) return;
    setStep("record");
    const maxMs = (it.seconds ?? 10) * 1000;
    setRemaining(maxMs);
    let recording: Recording;
    try {
      recording = await rec.record(maxMs, setRemaining);
    } catch (err) {
      setStep("error");
      setError(micErrorMessage(err));
      return;
    }
    if (ac.signal.aborted) return;
    setStep("upload");
    const ok = await upload(it.id, recording);
    if (ac.signal.aborted) return;
    if (!ok) {
      setUploadFailed((m) => ({ ...m, [it.id]: true }));
      markIssue(it.id, "upload_failed");
    }
    if (guided) {
      setStep("review");
      return;
    }
    advance(i);
  };

  const scenario = (
    <Card className="overflow-hidden">
      <div className="flex items-start gap-4 bg-linear-to-br from-speaking-50 to-white p-5 sm:p-6">
        <span className="grid size-11 shrink-0 place-items-center rounded-full bg-speaking-600 text-white shadow-sm">
          {isInterview ? <Mic className="size-5" /> : <Volume2 className="size-5" />}
        </span>
        <div>
          <div className="text-xs font-semibold tracking-wider text-speaking-700 uppercase">{isInterview ? "Interview" : "Scenario"}</div>
          <p className="mt-1 text-[15.5px] leading-7 text-slate-800">{st.scenario}</p>
          <p className="mt-1 text-sm text-slate-500">{st.intro}</p>
        </div>
      </div>
    </Card>
  );

  const stepper = (
    <div className="flex items-center justify-center gap-2" aria-label="Progress">
      {items.map((it, i) => {
        const done = !!recordings[it.id];
        const current = phase === "running" && i === index;
        return (
          <span
            key={it.id}
            className={cx(
              "grid size-8 place-items-center rounded-full text-xs font-semibold transition",
              current ? "bg-slate-900 text-white ring-4 ring-slate-900/10" : done ? "bg-speaking-600 text-white" : "bg-slate-100 text-slate-400",
            )}
            aria-label={`${isInterview ? "Question" : "Sentence"} ${i + 1}${done ? ", recorded" : ""}`}
          >
            {done && !current ? <Check className="size-4" /> : i + 1}
          </span>
        );
      })}
    </div>
  );

  if (phase === "intro") {
    return (
      <div className="mx-auto max-w-2xl space-y-5">
        {scenario}
        <Card className="p-6 sm:p-8">
          <h3 className="text-lg font-semibold text-slate-900">Before you start</h3>
          <ul className="mt-4 space-y-3 text-[15px] text-slate-700">
            <li className="flex gap-3">
              <Headphones className="mt-0.5 size-5 shrink-0 text-slate-400" /> Use headphones in a quiet room.
            </li>
            <li className="flex gap-3">
              <Volume2 className="mt-0.5 size-5 shrink-0 text-slate-400" />
              {isInterview
                ? "Each question plays once. Recording starts right after the tone, with no preparation time, as on test day."
                : "Each sentence plays once. After the tone, repeat it exactly as you heard it."}
            </li>
            <li className="flex gap-3">
              <Mic className="mt-0.5 size-5 shrink-0 text-slate-400" />
              {isInterview ? `You have ${items[0]?.seconds ?? 45} seconds for each answer.` : "The recording window is 8–12 seconds, depending on the sentence length."}
            </li>
          </ul>
          {!guided && <p className="mt-4 rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-900">Test mode: once you start, the prompts run automatically and you cannot re-record.</p>}
          <Button size="lg" variant="success" className="mt-6 w-full sm:w-auto" onClick={() => runItem(firstUndone === -1 ? 0 : firstUndone)}>
            <Mic className="size-5" /> {firstUndone > 0 ? "Continue" : "Start"}
          </Button>
          <p className="mt-3 text-xs text-slate-500">Your browser will ask for microphone access the first time.</p>
        </Card>
      </div>
    );
  }

  if (phase === "done") {
    return (
      <div className="mx-auto max-w-2xl space-y-5">
        {scenario}
        <Card className="p-6 text-center sm:p-8">
          <CircleCheck className="mx-auto size-10 text-speaking-500" />
          <h3 className="mt-3 text-lg font-semibold text-slate-900">All responses recorded</h3>
          <p className="mt-1 text-sm text-slate-500">Submit this part to {guided ? "listen back and mark yourself with the rubric" : "continue"}.</p>
          {guided && (
            <div className="mt-6 space-y-2 text-left">
              {items.map((it, i) => (
                <div key={it.id} className="flex items-center gap-3 rounded-xl bg-slate-50 px-4 py-2.5">
                  <span className="w-20 shrink-0 text-sm font-medium text-slate-600">
                    {isInterview ? "Question" : "Sentence"} {i + 1}
                  </span>
                  {recordings[it.id] ? <audio src={recordings[it.id].url} controls className="h-8 flex-1" /> : <span className="text-sm text-rose-600">Not saved</span>}
                  <button onClick={() => runItem(i)} className="rounded-lg p-1.5 text-slate-500 hover:bg-white hover:text-slate-900" aria-label={`Record ${isInterview ? "answer" : "sentence"} ${i + 1} again`}>
                    <RotateCcw className="size-4" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    );
  }

  const maxMs = (item?.seconds ?? 10) * 1000;
  return (
    <div className="mx-auto max-w-2xl space-y-5">
      {scenario}
      {stepper}
      <Card className="p-6 sm:p-8">
        <div className="text-center text-xs font-semibold tracking-wider text-slate-500 uppercase">
          {isInterview ? "Question" : "Sentence"} {index + 1} of {items.length}
        </div>

        {isInterview && (guided || step !== "prompt") && item?.text && (
          <p className="mx-auto mt-3 max-w-lg text-center text-[17px] leading-7 font-medium text-slate-900">{item.text}</p>
        )}

        <div className="mt-6 flex flex-col items-center">
          {step === "prompt" && (
            <>
              <div className="grid size-36 place-items-center rounded-full bg-speaking-50">
                <span className="flex h-10 items-end gap-1.5" aria-hidden>
                  {[0, 1, 2, 3, 4].map((k) => (
                    <span key={k} className="h-full w-1.5 origin-bottom animate-eq rounded-full bg-speaking-500" style={{ animationDelay: `${k * 0.12}s` }} />
                  ))}
                </span>
              </div>
              <p className="mt-4 font-semibold text-slate-900">Listen…</p>
              <p className="text-sm text-slate-500">{isInterview ? "The interviewer is asking a question." : "Listen carefully. You'll repeat it after the tone."}</p>
            </>
          )}
          {(step === "beep" || step === "record") && (
            <>
              <Ring ratio={step === "record" ? remaining / maxMs : 1} tone="rose">
                <div className="mx-auto grid size-12 animate-pulse-ring place-items-center rounded-full bg-rose-600 text-white">
                  <Mic className="size-6" />
                </div>
                <div className="mt-1.5 text-lg font-bold text-slate-900 tabular-nums" role="timer" aria-label={`Recording time remaining ${clock(step === "record" ? remaining : maxMs)}`}>{clock(step === "record" ? remaining : maxMs)}</div>
              </Ring>
              <p className="mt-4 font-semibold text-rose-600">{step === "beep" ? "Get ready…" : "Recording: speak now"}</p>
              <div className="mt-2 w-56">
                <LevelMeter level={rec.level} />
              </div>
              {step === "record" && (
                <Button variant="secondary" size="sm" className="mt-4" onClick={rec.stop}>
                  <Square className="size-3.5 fill-current" /> {isInterview ? "Finish answer" : "Done"}
                </Button>
              )}
            </>
          )}
          {step === "upload" && (
            <>
              <Ring ratio={1} tone="slate">
                <span className="text-sm font-medium text-slate-500">Saving…</span>
              </Ring>
              <p className="mt-4 text-sm text-slate-500">Saving your answer</p>
            </>
          )}
          {step === "review" && item && (
            <div className="w-full max-w-md text-center">
              <CircleCheck className="mx-auto size-9 text-speaking-500" />
              <p className="mt-2 font-semibold text-slate-900">{uploadFailed[item.id] ? "Recorded, but it couldn't be saved" : "Saved"}</p>
              {recordings[item.id] && <audio src={recordings[item.id].url} controls className="mt-4 h-10 w-full" />}
              {isInterview && item.tip && (
                <div className="mt-4 flex gap-2.5 rounded-xl bg-amber-50 px-4 py-3 text-left text-sm text-amber-900">
                  <Lightbulb className="mt-0.5 size-4 shrink-0" /> {item.tip}
                </div>
              )}
              <div className="mt-6 flex justify-center gap-2">
                <Button variant="secondary" onClick={() => runItem(index)}>
                  <RotateCcw className="size-4" /> Try again
                </Button>
                <Button onClick={() => advance(index)}>{index + 1 < items.length ? "Next" : "Finish"}</Button>
              </div>
            </div>
          )}
          {step === "error" && (
            <div className="max-w-md text-center">
              <p className="text-sm text-rose-600">{error}</p>
              <Button className="mt-4" onClick={() => runItem(index)}>
                Try again
              </Button>
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}
