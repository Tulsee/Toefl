import { CalendarDays, FileText, Mail, Megaphone, MessageSquare } from "lucide-react";
import { cx } from "../components/ui";
import { LETTERS, paragraphs } from "../lib/format";
import type { Mode, PublicGroup, PublicItem, RecordingRef } from "../lib/types";
import type { QuestionTiming } from "./questionTimers";

export interface TaskProps {
  sessionId: string;
  group: PublicGroup;
  mode: Mode;
  pauseTimers: boolean;
  get: (itemId: string) => unknown;
  set: (itemId: string, value: unknown) => void;
  recordings: Record<string, RecordingRef>;
  onRecorded: (itemId: string, rec: RecordingRef) => void;
  /** Mark an item locally (e.g. technical problem) and save it. */
  markIssue: (itemId: string, issue: string) => void;
}

export function ChoiceQuestion({
  item,
  number,
  value,
  onChange,
  timing,
}: {
  item: PublicItem;
  number?: number;
  value: string | undefined;
  onChange: (v: string) => void;
  timing: QuestionTiming;
}) {
  const name = `q-${item.id}-${number ?? 0}`;
  return (
    <fieldset {...timing.interaction} className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-[0_1px_2px_rgb(15_23_42/0.04)]">
      <legend className="sr-only">{item.prompt}</legend>
      <div className="flex items-start justify-between gap-3">
        <p className="text-[15.5px] leading-7 font-medium text-slate-900" aria-hidden>
          {number !== undefined && <span className="mr-2 text-slate-400 tabular-nums">{number}.</span>}
          {item.prompt}
        </p>
        {timing.timer}
      </div>
      <div className="mt-4 space-y-2.5">
        {item.options?.map((o, i) => {
          const selected = value === o.id;
          return (
            <label
              key={o.id}
              className={cx(
                "flex cursor-pointer items-start gap-3 rounded-xl border px-4 py-3 text-[15px] leading-6 transition",
                "has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-indigo-500",
                selected ? "border-slate-900 bg-slate-50 ring-1 ring-slate-900" : "border-slate-200 hover:border-slate-300 hover:bg-slate-50/70",
              )}
            >
              <input type="radio" name={name} className="sr-only" checked={selected} onChange={() => onChange(o.id)} />
              <span
                className={cx(
                  "grid size-7 shrink-0 place-items-center rounded-full border text-[13px] font-semibold transition",
                  selected ? "border-slate-900 bg-slate-900 text-white" : "border-slate-300 text-slate-500",
                )}
              >
                {LETTERS[i]}
              </span>
              <span className="pt-0.5 text-slate-800">{o.text}</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

const FORMAT_META: Record<string, { label: string; icon: typeof Mail }> = {
  notice: { label: "Notice", icon: Megaphone },
  email: { label: "Email", icon: Mail },
  messages: { label: "Messages", icon: MessageSquare },
  schedule: { label: "Schedule", icon: CalendarDays },
  article: { label: "Passage", icon: FileText },
};

const CHAT = /^(.+?) \((.+?)\): (.*)$/;

/** Everyday text rendered in a format that looks like the real thing. */
export function DailyText({ format, heading, text, highlight }: { format: string; heading?: string | null; text: string; highlight?: (t: string) => React.ReactNode }) {
  const meta = FORMAT_META[format] ?? { label: "Text", icon: FileText };
  const Icon = meta.icon;
  const render = (t: string) => (highlight ? highlight(t) : t);

  if (format === "messages") {
    const lines = text.split("\n").filter(Boolean);
    const speakers: string[] = [];
    return (
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="flex items-center gap-2 border-b border-slate-200 bg-slate-50 px-5 py-3 text-sm font-semibold text-slate-700">
          <Icon className="size-4 text-slate-500" /> {heading ?? meta.label}
        </div>
        <div className="space-y-3 bg-slate-50/40 p-5">
          {lines.map((line, i) => {
            const m = CHAT.exec(line);
            if (!m) return <p key={i}>{render(line)}</p>;
            const [, who, time, msg] = m;
            if (!speakers.includes(who)) speakers.push(who);
            const right = speakers.indexOf(who) === 0;
            return (
              <div key={i} className={cx("flex", right ? "justify-end" : "justify-start")}>
                <div className={cx("max-w-[85%] rounded-2xl px-4 py-2.5 text-[15px] leading-6 shadow-sm", right ? "rounded-br-md bg-reading-600 text-white" : "rounded-bl-md bg-white text-slate-800 ring-1 ring-slate-200")}>
                  <div className={cx("mb-0.5 text-xs font-semibold", right ? "text-white/80" : "text-slate-500")}>
                    {who} · {time}
                  </div>
                  {render(msg)}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  return (
    <div className={cx("overflow-hidden rounded-2xl border bg-white shadow-sm", format === "notice" ? "border-amber-200" : "border-slate-200")}>
      <div className={cx("flex items-center gap-2 border-b px-5 py-3 text-sm font-semibold", format === "notice" ? "border-amber-200 bg-amber-50 text-amber-900" : "border-slate-200 bg-slate-50 text-slate-700")}>
        <Icon className="size-4 opacity-70" /> {meta.label}
      </div>
      <div className="px-5 py-5">
        {heading && <h3 className="mb-3 text-[17px] font-semibold text-slate-900">{heading}</h3>}
        <div className="space-y-3 text-[15.5px] leading-7 whitespace-pre-line text-slate-800">
          {paragraphs(text).map((p, i) => (
            <p key={i}>{render(p)}</p>
          ))}
        </div>
      </div>
    </div>
  );
}
