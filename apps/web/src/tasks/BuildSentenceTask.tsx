import { RotateCcw } from "lucide-react";
import { useRef } from "react";
import { Card, cx } from "../components/ui";
import { capFirst } from "../lib/format";
import type { PublicItem } from "../lib/types";
import { useQuestionTimers, type QuestionTiming } from "./questionTimers";
import type { TaskProps } from "./shared";

export function BuildSentenceTask(props: TaskProps) {
  const { group, get, set } = props;
  const timing = useQuestionTimers(props);
  const st = group.stimulus as { speaker: string; context: string; respondent: string };
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      {group.items.map((item) => (
        <SentenceBuilder key={item.id} item={item} speaker={st.speaker} context={st.context} respondent={st.respondent} value={(get(item.id) as string[] | undefined) ?? []} onChange={(v) => set(item.id, v)} timing={timing(item.id)} />
      ))}
      <p className="text-center text-xs text-slate-500">
        Tip: use Tab to reach a word group and Enter to place it. On a placed group, use ← → to move it or Enter to remove it.
      </p>
    </div>
  );
}

function SentenceBuilder({
  item,
  speaker,
  context,
  respondent,
  value,
  onChange,
  timing,
}: {
  item: PublicItem;
  speaker: string;
  context: string;
  respondent: string;
  value: string[];
  onChange: (v: string[]) => void;
  timing: QuestionTiming;
}) {
  const chunks = item.chunks ?? [];
  const byId = Object.fromEntries(chunks.map((c) => [c.id, c]));
  const placed = value.filter((id) => byId[id]);
  const available = chunks.filter((c) => !placed.includes(c.id));
  const placedRefs = useRef<(HTMLButtonElement | null)[]>([]);

  const move = (i: number, dir: -1 | 1) => {
    const j = i + dir;
    if (j < 0 || j >= placed.length) return;
    const next = [...placed];
    [next[i], next[j]] = [next[j], next[i]];
    onChange(next);
    requestAnimationFrame(() => placedRefs.current[j]?.focus());
  };

  return (
    <Card {...timing.interaction} className="p-5 sm:p-7">
      <div className="space-y-4">
        <div className="flex items-start gap-3">
          <span className="grid size-9 shrink-0 place-items-center rounded-full bg-slate-800 text-sm font-bold text-white">{speaker[0]}</span>
          <div className="rounded-2xl rounded-tl-md bg-slate-100 px-4 py-3">
            <div className="text-xs font-semibold text-slate-500">{speaker}</div>
            <div className="mt-0.5 text-[15.5px] text-slate-800">{context}</div>
          </div>
          <div className="ml-auto">{timing.timer}</div>
        </div>
        <div className="flex items-start justify-end gap-3">
          <div className="min-w-0 flex-1 rounded-2xl rounded-tr-md bg-writing-50 px-4 py-3 ring-1 ring-writing-200 sm:flex-none sm:min-w-[70%]">
            <div className="text-xs font-semibold text-writing-700">{respondent}</div>
            <div className="mt-2 flex min-h-11 flex-wrap items-center gap-2" aria-label="Your sentence" role="list">
              {placed.map((id, i) => (
                <button
                  key={id}
                  role="listitem"
                  ref={(el) => {
                    placedRefs.current[i] = el;
                  }}
                  onClick={() => onChange(placed.filter((_, k) => k !== i))}
                  onKeyDown={(e) => {
                    if (e.key === "ArrowLeft") {
                      e.preventDefault();
                      move(i, -1);
                    } else if (e.key === "ArrowRight") {
                      e.preventDefault();
                      move(i, 1);
                    }
                  }}
                  aria-label={`${byId[id].text}, position ${i + 1}. Enter removes it; arrow keys move it.`}
                  className="rounded-lg bg-white px-3 py-1.5 text-[15px] font-medium text-slate-900 shadow-sm ring-1 ring-writing-300 transition hover:ring-writing-500"
                >
                  {i === 0 ? capFirst(byId[id].text) : byId[id].text}
                </button>
              ))}
              {available.map((c) => (
                <span key={c.id} className="h-9 w-14 rounded-lg border-2 border-dashed border-writing-200" aria-hidden />
              ))}
              <span className="text-xl font-semibold text-slate-700">{item.end}</span>
            </div>
          </div>
          <span className="grid size-9 shrink-0 place-items-center rounded-full bg-writing-600 text-sm font-bold text-white">{respondent[0]}</span>
        </div>
      </div>

      <div className="mt-6 border-t border-slate-100 pt-5">
        <div className="mb-3 flex items-center justify-between">
          <span className="text-xs font-semibold tracking-wider text-slate-500 uppercase">Word groups</span>
          {placed.length > 0 && (
            <button onClick={() => onChange([])} className="inline-flex items-center gap-1 text-[13px] font-medium text-slate-500 hover:text-slate-900">
              <RotateCcw className="size-3.5" /> Reset
            </button>
          )}
        </div>
        <div className="flex min-h-10 flex-wrap gap-2">
          {available.map((c) => (
            <button
              key={c.id}
              onClick={() => onChange([...placed, c.id])}
              className={cx("rounded-lg bg-white px-3 py-1.5 text-[15px] font-medium text-slate-800 shadow-sm ring-1 ring-slate-300 transition hover:-translate-y-px hover:ring-slate-500")}
            >
              {c.text}
            </button>
          ))}
          {!available.length && <span className="text-sm text-slate-400">All word groups placed.</span>}
        </div>
      </div>
    </Card>
  );
}
