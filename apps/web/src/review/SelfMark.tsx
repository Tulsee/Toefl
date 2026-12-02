import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CircleCheck, ClipboardCheck } from "lucide-react";
import { useState } from "react";
import { Button, cx } from "../components/ui";
import { api } from "../lib/api";
import type { GradeEntry, Rubric } from "../lib/types";

interface Props {
  sessionId: string;
  itemKey: string;
  rubric: Rubric;
  saved?: GradeEntry;
  compact?: boolean;
}

/** Rubric-guided self-assessment. Practice estimate only, never shown as an official score. */
export function SelfMark({ sessionId, itemKey, rubric, saved, compact }: Props) {
  const qc = useQueryClient();
  const savedScore = saved?.max_score === rubric.scale ? saved.score : null;
  const [score, setScore] = useState<number | null>(savedScore);
  const [checks, setChecks] = useState<Record<string, boolean>>(saved?.detail?.checks ?? {});
  const [note, setNote] = useState<string>(saved?.detail?.note ?? "");
  const [justSaved, setJustSaved] = useState(false);

  const save = useMutation({
    mutationFn: () => api.post(`/sessions/${sessionId}/self-marks`, { item_key: itemKey, score, checks, note }),
    onSuccess: () => {
      setJustSaved(true);
      setTimeout(() => setJustSaved(false), 2500);
      void qc.invalidateQueries({ queryKey: ["review", sessionId] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const dirty = score !== savedScore || note !== (saved?.detail?.note ?? "") || JSON.stringify(checks) !== JSON.stringify(saved?.detail?.checks ?? {});

  return (
    <div className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-semibold text-slate-900">
          <ClipboardCheck className="size-[18px] text-indigo-600" /> Mark your response
        </div>
        {saved && (
          <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold text-indigo-700 ring-1 ring-indigo-200">
            Saved: {saved.score} / {saved.max_score}
          </span>
        )}
      </div>
      {!compact && <p className="mt-1 text-sm text-slate-600">{rubric.how_to_judge}</p>}

      {!compact && rubric.dimensions.length > 0 && (
        <div className="mt-4">
          <div className="text-xs font-semibold tracking-wider text-slate-500 uppercase">Check what your response did</div>
          <div className="mt-2 grid gap-2 sm:grid-cols-2">
            {rubric.dimensions.map((d, i) => (
              <label key={i} className="flex cursor-pointer items-start gap-2.5 rounded-lg bg-white px-3 py-2 text-sm text-slate-700 ring-1 ring-slate-200 hover:ring-slate-300">
                <input type="checkbox" className="mt-0.5 size-4 accent-indigo-600" checked={!!checks[String(i)]} onChange={(e) => setChecks((c) => ({ ...c, [String(i)]: e.target.checked }))} />
                {d}
              </label>
            ))}
          </div>
        </div>
      )}

      <div className="mt-4 text-xs font-semibold tracking-wider text-slate-500 uppercase">Choose the description that fits best</div>
      <div role="radiogroup" aria-label="Score" className={cx("mt-2 grid gap-2", compact ? "sm:grid-cols-3" : "")}>
        {[...rubric.levels].sort((a, b) => b.score - a.score).map((level) => {
          const active = score === level.score;
          return (
            <button
              key={level.score}
              role="radio"
              aria-checked={active}
              onClick={() => setScore(level.score)}
              className={cx(
                "flex items-start gap-3 rounded-xl px-3.5 py-2.5 text-left transition",
                active ? "bg-slate-900 text-white shadow-sm" : "bg-white ring-1 ring-slate-200 hover:ring-slate-400",
              )}
            >
              <span className={cx("grid size-8 shrink-0 place-items-center rounded-lg text-sm font-bold tabular-nums", active ? "bg-white/15" : "bg-slate-100 text-slate-700")}>{level.score}</span>
              <span className="min-w-0">
                <span className={cx("block text-sm font-semibold", active ? "text-white" : "text-slate-900")}>{level.label}</span>
                <span className={cx("block text-[13px] leading-5", active ? "text-white/80" : "text-slate-500")}>{level.descriptor}</span>
              </span>
            </button>
          );
        })}
      </div>

      {!compact && (
        <textarea
          value={note}
          onChange={(e) => setNote(e.target.value)}
          rows={2}
          placeholder="Note to yourself (optional): what would you change next time?"
          className="mt-4 w-full rounded-xl border-0 bg-white px-3.5 py-2.5 text-sm ring-1 ring-slate-200 placeholder:text-slate-400 focus:ring-2 focus:ring-indigo-500 focus:outline-none"
        />
      )}

      <div className="mt-3 flex items-center gap-3">
        <Button size="sm" variant="brand" disabled={score === null || !dirty} loading={save.isPending} onClick={() => save.mutate()}>
          {saved ? "Update mark" : "Save mark"}
        </Button>
        {justSaved && (
          <span className="inline-flex items-center gap-1 text-sm font-medium text-emerald-600">
            <CircleCheck className="size-4" /> Saved
          </span>
        )}
        {save.isError && <span className="text-sm text-rose-600">{(save.error as Error).message}</span>}
      </div>
      <p className="mt-3 text-xs text-slate-500">Self-marks are practice estimates to track your progress. They are not official TOEFL scores.</p>
    </div>
  );
}
