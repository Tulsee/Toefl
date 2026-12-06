import { Card } from "../components/ui";
import { useQuestionTimers } from "./questionTimers";
import type { TaskProps } from "./shared";

interface Segment {
  type: "text" | "blank";
  text?: string;
  id?: string;
  prefix?: string;
  length?: number;
}

export function ClozeTask(props: TaskProps) {
  const { group, get, set } = props;
  const timing = useQuestionTimers(props);
  const segments: Segment[] = group.stimulus.segments;
  const blanks = segments.filter((s) => s.type === "blank");
  const filled = blanks.filter((b) => String(get(b.id!) ?? "").trim()).length;

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_260px]">
      <Card className="p-6 sm:p-8">
        <p className="text-[17px] leading-[2.6] whitespace-pre-line text-slate-800">
          {segments.map((seg, i) => {
            if (seg.type === "text") return <span key={i}>{seg.text}</span>;
            const { interaction, timer } = timing(seg.id!);
            return (
              <span key={i} {...interaction} className="inline-flex items-baseline whitespace-nowrap">
                <span className="font-medium text-slate-900">{seg.prefix}</span>
                <input
                  value={String(get(seg.id!) ?? "")}
                  onChange={(e) => set(seg.id!, e.target.value)}
                  aria-label={`Missing letters for the word that starts with "${seg.prefix}" (${seg.length} letters)`}
                  spellCheck={false}
                  autoComplete="off"
                  autoCapitalize="off"
                  maxLength={(seg.length ?? 4) + 4}
                  placeholder={"_".repeat(seg.length ?? 3)}
                  style={{ width: `${Math.max(seg.length ?? 3, 2) * 0.72 + 1}em` }}
                  className="mx-0.5 rounded-md border-b-2 border-reading-300 bg-reading-50 px-1 font-mono text-[16px] font-semibold tracking-[0.12em] text-reading-700 placeholder:text-reading-300 focus:border-reading-600 focus:bg-white focus:outline-none"
                />
                {timer}
              </span>
            );
          })}
        </p>
      </Card>
      <aside className="space-y-4">
        <Card className="p-5">
          <div className="text-sm font-semibold text-slate-900">How to answer</div>
          <p className="mt-1.5 text-sm leading-6 text-slate-500">
            Type the missing letters to finish each word. The underscores show how many letters are missing. Use grammar and meaning from the whole passage.
          </p>
        </Card>
        <Card className="p-5">
          <div className="flex items-baseline justify-between text-sm">
            <span className="font-semibold text-slate-900">Completed</span>
            <span className="text-slate-500 tabular-nums">
              {filled} / {blanks.length}
            </span>
          </div>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {blanks.map((b, i) => (
              <span
                key={b.id}
                className={`grid size-7 place-items-center rounded-md text-xs font-semibold ${String(get(b.id!) ?? "").trim() ? "bg-reading-600 text-white" : "bg-slate-100 text-slate-400"}`}
              >
                {i + 1}
              </span>
            ))}
          </div>
        </Card>
      </aside>
    </div>
  );
}
