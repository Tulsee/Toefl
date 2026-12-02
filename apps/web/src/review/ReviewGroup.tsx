import { CircleCheck, CircleX, Lightbulb, MinusCircle, Pause, Play, Quote } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Card, cx, Pill, SectionBadge } from "../components/ui";
import { capFirst, countWords, highlightRanges, LETTERS, paragraphs } from "../lib/format";
import { TASK_NAMES } from "../lib/sections";
import type { ReviewGroupData } from "../lib/types";
import { DailyText } from "../tasks/shared";
import { DiscussionPrompt, EmailPrompt } from "../tasks/WritingTask";
import { SelfMark } from "./SelfMark";
import { Coach } from "./Coach";

interface Props {
  group: ReviewGroupData;
  sessionId: string;
  showHeader?: boolean;
}

export function ReviewGroup({ group, sessionId, showHeader = true }: Props) {
  return (
    <div className="space-y-4">
      {showHeader && (
        <div className="flex flex-wrap items-center gap-2">
          <SectionBadge section={group.section} size="sm" label={TASK_NAMES[group.task]} />
          <span className="text-sm font-semibold text-slate-900">{group.title}</span>
          <Pill>{group.level}</Pill>
          {group.review_state !== "reviewed" && <Pill tone="amber">Draft content</Pill>}
        </div>
      )}
      <Body group={group} sessionId={sessionId} />
    </div>
  );
}

function Body({ group, sessionId }: { group: ReviewGroupData; sessionId: string }) {
  switch (group.task) {
    case "complete_words":
      return <ClozeReview group={group} />;
    case "daily_life":
    case "academic_passage":
      return <ReadingReview group={group} />;
    case "choose_response":
    case "conversation":
    case "announcement":
    case "academic_talk":
      return <ListeningReview group={group} />;
    case "build_sentence":
      return <SentenceReview group={group} />;
    case "email":
    case "academic_discussion":
      return <WritingReview group={group} sessionId={sessionId} />;
    case "listen_repeat":
    case "interview":
      return <SpeakingReview group={group} sessionId={sessionId} />;
  }
}

function Mark({ correct, skipped }: { correct: boolean | null | undefined; skipped?: boolean }) {
  if (skipped) return <MinusCircle className="size-5 shrink-0 text-slate-400" aria-label="Not answered" />;
  return correct ? <CircleCheck className="size-5 shrink-0 text-emerald-500" aria-label="Correct" /> : <CircleX className="size-5 shrink-0 text-rose-500" aria-label="Incorrect" />;
}

/* ------------------------------------------------------------------ reading: complete the words */
function ClozeReview({ group }: { group: ReviewGroupData }) {
  const blanks = group.blanks ?? [];
  const idx = Object.fromEntries(blanks.map((b, i) => [b.id, i]));
  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <Card className="p-6">
        <p className="text-[16px] leading-[2.3] text-slate-800">
          {group.segments?.map((seg, i) => {
            if (seg.type === "text") return <span key={i}>{seg.text}</span>;
            const b = blanks[idx[seg.id!]];
            const given = String(group.responses[seg.id!] ?? "").trim();
            const ok = group.grades[seg.id!]?.auto?.correct;
            return (
              <span key={i} className={cx("rounded px-1 py-0.5 font-medium", ok ? "bg-emerald-50 text-emerald-800" : "bg-rose-50 text-rose-800")}>
                {b.prefix}
                {ok ? <u className="decoration-emerald-400 underline-offset-4">{b.answers[0]}</u> : (
                  <>
                    {given && <s className="text-rose-400">{given}</s>}
                    <u className="decoration-rose-400 underline-offset-4">{b.answers[0]}</u>
                  </>
                )}
                <sup className="ml-0.5 text-[10px] text-slate-400">{idx[seg.id!] + 1}</sup>
              </span>
            );
          })}
        </p>
      </Card>
      <div className="space-y-2">
        {blanks.map((b, i) => {
          const g = group.grades[b.id]?.auto;
          const given = String(group.responses[b.id] ?? "").trim();
          return (
            <div key={b.id} className="flex gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3">
              <Mark correct={g?.correct} skipped={!given} />
              <div className="min-w-0 text-sm">
                <div className="font-semibold text-slate-900">
                  {i + 1}. {b.word}
                  {!g?.correct && given && <span className="ml-2 font-normal text-slate-500">you wrote “{b.prefix}{given}”</span>}
                </div>
                {group.explanations?.[i] && <div className="mt-0.5 text-slate-600">{group.explanations[i]}</div>}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ choice questions */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function ChoiceReview({ item, number, given, correct }: { item: any; number?: number; given: unknown; correct: boolean | null | undefined }) {
  const skipped = given === undefined || given === null || given === "";
  return (
    <Card className="p-5">
      <div className="flex gap-3">
        <Mark correct={correct} skipped={skipped} />
        <p className="text-[15px] leading-6 font-medium text-slate-900">
          {number !== undefined && <span className="mr-1.5 text-slate-400">{number}.</span>}
          {item.prompt}
        </p>
      </div>
      <div className="mt-3 space-y-1.5 pl-8">
        {item.options.map((o: { id: string; text: string }, i: number) => {
          const isAnswer = o.id === item.answer;
          const isGiven = o.id === given;
          return (
            <div
              key={o.id}
              className={cx(
                "flex items-start gap-2.5 rounded-lg px-3 py-2 text-sm",
                isAnswer ? "bg-emerald-50 text-emerald-900 ring-1 ring-emerald-200" : isGiven ? "bg-rose-50 text-rose-900 ring-1 ring-rose-200" : "text-slate-600",
              )}
            >
              <span className="w-4 shrink-0 font-semibold">{LETTERS[i]}</span>
              <span className="flex-1">
                {o.text}
                {item.option_notes?.[o.id] && !isAnswer && (isGiven || skipped) && <span className="mt-0.5 block text-[13px] opacity-80">{item.option_notes[o.id]}</span>}
              </span>
              {isAnswer && <span className="text-xs font-semibold">Correct answer</span>}
              {isGiven && !isAnswer && <span className="text-xs font-semibold">Your answer</span>}
            </div>
          );
        })}
      </div>
      <div className="mt-3 ml-8 flex gap-2.5 rounded-xl bg-slate-50 px-4 py-3 text-sm text-slate-700">
        <Lightbulb className="mt-0.5 size-4 shrink-0 text-amber-500" />
        <span>{item.explanation}</span>
      </div>
      {item.evidence?.length > 0 && (
        <div className="mt-2 ml-8 flex gap-2.5 px-4 text-[13px] text-slate-500">
          <Quote className="mt-0.5 size-3.5 shrink-0" />
          <span>
            Evidence: {item.evidence.map((e: string, i: number) => <span key={i} className="mr-1 italic">“{e}”</span>)}
          </span>
        </div>
      )}
    </Card>
  );
}

function Highlighted({ text, quotes }: { text: string; quotes: string[] }) {
  return (
    <>
      {highlightRanges(text, quotes).map((r, i) =>
        r.mark ? (
          <mark key={i} className="rounded bg-amber-100 px-0.5 text-inherit">
            {r.text}
          </mark>
        ) : (
          <span key={i}>{r.text}</span>
        ),
      )}
    </>
  );
}

function ReadingReview({ group }: { group: ReviewGroupData }) {
  const st = group.stimulus;
  const items = group.items ?? [];
  const quotes = items.flatMap((i) => i.evidence ?? []);
  const multi = items.length > 1;
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <div className="lg:sticky lg:top-24 lg:self-start">
        {group.task === "academic_passage" ? (
          <Card className="p-6">
            <h3 className="text-lg font-semibold text-slate-900">{st.heading ?? group.title}</h3>
            <div className="mt-3 space-y-3 text-[15px] leading-7 text-slate-800">
              {paragraphs(st.text).map((p, i) => (
                <p key={i}>
                  <Highlighted text={p} quotes={quotes} />
                </p>
              ))}
            </div>
          </Card>
        ) : (
          <DailyText format={st.format} heading={st.heading} text={st.text} highlight={(t) => <Highlighted text={t} quotes={quotes} />} />
        )}
        <p className="mt-2 text-xs text-slate-500">Highlighted text is the evidence for the answers.</p>
      </div>
      <div className="space-y-3">
        {items.map((item, i) => (
          <ChoiceReview key={item.id} item={item} number={multi ? i + 1 : undefined} given={group.responses[item.id]} correct={group.grades[item.id]?.auto?.correct} />
        ))}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ listening */
function Transcript({ group }: { group: ReviewGroupData }) {
  const lines: { speaker: string; voice: string; text: string }[] = group.stimulus.lines;
  const timing = group.timing;
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const [active, setActive] = useState(-1);
  const [playing, setPlaying] = useState(false);
  const quotes = (group.items ?? []).flatMap((i) => i.evidence ?? []);

  useEffect(() => () => audioRef.current?.pause(), []);

  const ensure = () => {
    if (!group.audio) return null;
    if (!audioRef.current) {
      const a = new Audio(group.audio.url);
      a.ontimeupdate = () => {
        const ms = a.currentTime * 1000;
        setActive(timing?.findIndex((t) => ms >= t.start_ms - 150 && ms <= t.end_ms + 250) ?? -1);
      };
      a.onplay = () => setPlaying(true);
      a.onpause = () => setPlaying(false);
      a.onended = () => {
        setPlaying(false);
        setActive(-1);
      };
      audioRef.current = a;
    }
    return audioRef.current;
  };

  const playLine = (i: number) => {
    const a = ensure();
    if (!a || !timing?.[i]) return;
    a.currentTime = timing[i].start_ms / 1000;
    void a.play();
  };

  return (
    <Card className="p-5">
      <div className="flex items-center justify-between">
        <div className="text-sm font-semibold text-slate-900">Transcript</div>
        {group.audio && (
          <button
            onClick={() => {
              const a = ensure();
              if (!a) return;
              if (a.paused) void a.play();
              else a.pause();
            }}
            className="inline-flex items-center gap-1.5 rounded-lg bg-listening-50 px-3 py-1.5 text-[13px] font-semibold text-listening-700 hover:bg-listening-100"
          >
            {playing ? <Pause className="size-3.5" /> : <Play className="size-3.5" />} {playing ? "Pause" : "Play audio"}
          </button>
        )}
      </div>
      <p className="mt-1 text-[13px] text-slate-500">{group.stimulus.setting}</p>
      <div className="mt-3 space-y-1">
        {lines.map((l, i) => (
          <button
            key={i}
            onClick={() => playLine(i)}
            disabled={!timing}
            className={cx("block w-full rounded-lg px-3 py-2 text-left text-[15px] leading-7 transition", active === i ? "bg-listening-50 ring-1 ring-listening-200" : "hover:bg-slate-50")}
          >
            <span className={cx("mr-2 text-xs font-bold tracking-wide uppercase", l.voice === "female" ? "text-listening-600" : "text-slate-500")}>{l.speaker}</span>
            <span className="text-slate-800">
              <Highlighted text={l.text} quotes={quotes} />
            </span>
          </button>
        ))}
      </div>
      {timing && <p className="mt-2 text-xs text-slate-400">Click a line to hear it again.</p>}
    </Card>
  );
}

function ListeningReview({ group }: { group: ReviewGroupData }) {
  const items = group.items ?? [];
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <div className="lg:sticky lg:top-24 lg:self-start">
        <Transcript group={group} />
      </div>
      <div className="space-y-3">
        {items.map((item, i) => (
          <ChoiceReview key={item.id} item={item} number={items.length > 1 ? i + 1 : undefined} given={group.responses[item.id]} correct={group.grades[item.id]?.auto?.correct} />
        ))}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ writing: build a sentence */
function SentenceReview({ group }: { group: ReviewGroupData }) {
  const st = group.stimulus;
  return (
    <div className="space-y-3">
      {(group.items ?? []).map((item) => {
        const byId: Record<string, string> = Object.fromEntries(item.chunks.map((c: { id: string; text: string }) => [c.id, c.text]));
        const sentence = (ids: string[]) => capFirst(ids.map((id) => byId[id]).join(" ")) + (item.end ?? ".");
        const given = (group.responses[item.id] as string[] | undefined) ?? [];
        const ok = group.grades[item.id]?.auto?.correct;
        return (
          <Card key={item.id} className="p-5">
            <div className="text-sm text-slate-500">
              <span className="font-semibold text-slate-700">{st.speaker}:</span> {st.context}
            </div>
            <div className="mt-3 flex gap-3">
              <Mark correct={ok} skipped={!given.length} />
              <div className="space-y-1.5 text-[15px]">
                {given.length > 0 && !ok && (
                  <div className="text-rose-700">
                    <span className="mr-2 text-xs font-semibold tracking-wide text-rose-500 uppercase">You</span>
                    {sentence(given)}
                    {given.length < item.chunks.length && <span className="ml-1 text-xs">(incomplete)</span>}
                  </div>
                )}
                {(item.answers as string[][]).map((ans, i) => (
                  <div key={i} className="text-emerald-800">
                    <span className="mr-2 text-xs font-semibold tracking-wide text-emerald-600 uppercase">{i === 0 ? "Answer" : "Also correct"}</span>
                    {sentence(ans)}
                  </div>
                ))}
              </div>
            </div>
            <div className="mt-3 ml-8 flex gap-2.5 rounded-xl bg-slate-50 px-4 py-3 text-sm text-slate-700">
              <Lightbulb className="mt-0.5 size-4 shrink-0 text-amber-500" />
              {item.explanation}
            </div>
          </Card>
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------------ writing: email / discussion */
function Samples({ samples }: { samples: NonNullable<ReviewGroupData["samples"]> }) {
  const sorted = [...samples].sort((a, b) => b.level - a.level);
  const [open, setOpen] = useState(0);
  if (!sorted.length) return null;
  return (
    <Card className="overflow-hidden">
      <div className="flex items-center gap-1 border-b border-slate-200 bg-slate-50 px-3 pt-3">
        <span className="mr-2 pb-2.5 pl-2 text-sm font-semibold text-slate-900">Sample responses</span>
        {sorted.map((s, i) => (
          <button
            key={i}
            onClick={() => setOpen(i)}
            className={cx("rounded-t-lg px-3.5 py-2 text-[13px] font-semibold", open === i ? "bg-white text-slate-900 ring-1 ring-slate-200" : "text-slate-500 hover:text-slate-800")}
          >
            Level {s.level}
          </button>
        ))}
      </div>
      <div className="p-5">
        <p className="text-[15px] leading-7 whitespace-pre-line text-slate-800">{sorted[open].text}</p>
        <div className="mt-4 rounded-xl bg-indigo-50/60 px-4 py-3 text-sm text-slate-700">
          <span className="font-semibold text-indigo-900">Why this is a {sorted[open].level}: </span>
          {sorted[open].commentary}
        </div>
      </div>
    </Card>
  );
}

function WritingReview({ group, sessionId }: { group: ReviewGroupData; sessionId: string }) {
  const text = String(group.responses.response ?? "");
  const words = countWords(text);
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <div className="space-y-4">
        {group.task === "email" ? <EmailPrompt st={group.stimulus} /> : <DiscussionPrompt st={group.stimulus} />}
        <Samples samples={group.samples ?? []} />
      </div>
      <div className="space-y-4">
        <Card className="overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3">
            <span className="text-sm font-semibold text-slate-900">Your response</span>
            <span className="text-[13px] text-slate-500 tabular-nums">{words} words</span>
          </div>
          <p className="min-h-32 px-5 py-4 text-[15px] leading-7 whitespace-pre-line text-slate-800">{text || <span className="text-slate-400 italic">No response was written.</span>}</p>
        </Card>
        {text.trim() && <Coach sessionId={sessionId} itemKey={`${group.id}:response`} />}
        {group.rubric && <SelfMark sessionId={sessionId} itemKey={`${group.id}:response`} rubric={group.rubric} saved={group.grades.response?.self} />}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ speaking */
function SpeakingReview({ group, sessionId }: { group: ReviewGroupData; sessionId: string }) {
  const isInterview = group.task === "interview";
  const items = group.items ?? [];
  return (
    <div className="space-y-4">
      <Card className="p-5 text-[15px] text-slate-700">{group.stimulus.scenario}</Card>
      {items.map((item, i) => {
        const recording = group.recordings[item.id];
        const model = group.item_audio?.[item.id];
        const samples = (group.samples ?? []).filter((s) => s.item_id === item.id);
        return (
          <Card key={item.id} className="p-5">
            <div className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
              {isInterview ? "Question" : "Sentence"} {i + 1}
            </div>
            <p className="mt-1.5 text-[16px] leading-7 font-medium text-slate-900">{item.text}</p>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <div className="rounded-xl bg-slate-50 p-3">
                <div className="mb-1.5 text-xs font-semibold text-slate-500">{isInterview ? "Question audio" : "Model"}</div>
                {model ? <audio src={model.url} controls className="h-9 w-full" /> : <span className="text-sm text-slate-400">No audio file</span>}
              </div>
              <div className="rounded-xl bg-speaking-50 p-3">
                <div className="mb-1.5 text-xs font-semibold text-speaking-700">You</div>
                {recording ? <audio src={recording.url} controls className="h-9 w-full" /> : <span className="text-sm text-slate-500">No recording was saved.</span>}
              </div>
            </div>
            {isInterview && item.tip && (
              <div className="mt-3 flex gap-2.5 rounded-xl bg-amber-50 px-4 py-3 text-sm text-amber-900">
                <Lightbulb className="mt-0.5 size-4 shrink-0" /> {item.tip}
              </div>
            )}
            {recording && <Coach sessionId={sessionId} itemKey={`${group.id}:${item.id}`} speech />}
            {samples.length > 0 && (
              <div className="mt-4">
                <Samples samples={samples} />
              </div>
            )}
            {group.rubric && (
              <div className="mt-4">
                <SelfMark sessionId={sessionId} itemKey={`${group.id}:${item.id}`} rubric={group.rubric} saved={group.grades[item.id]?.self} compact={!isInterview} />
              </div>
            )}
          </Card>
        );
      })}
    </div>
  );
}
