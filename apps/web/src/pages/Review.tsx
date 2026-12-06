import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ChevronDown, ClipboardCheck, Info, Play, Route } from "lucide-react";
import { useState } from "react";
import { useParams } from "react-router-dom";
import { Button, ButtonLink, Card, cx, ErrorState, FullPageSpinner, Pill, ProgressBar, SectionBadge, SectionIcon } from "../components/ui";
import { api } from "../lib/api";
import { pct, shortDate } from "../lib/format";
import { useStartSession } from "../lib/hooks";
import { SECTION, TASK_NAMES } from "../lib/sections";
import type { PartReview, ReviewData } from "../lib/types";
import { ReviewGroup } from "../review/ReviewGroup";

const KIND_LABEL = { daily: "Daily practice", drill: "Practice", section: "Section test", diagnostic: "Diagnostic", mock: "Reviewed benchmark", practice_mock: "Full practice mock" } as const;

export function Review() {
  const { sid = "" } = useParams();
  const q = useQuery({ queryKey: ["review", sid], queryFn: () => api.get<ReviewData>(`/sessions/${sid}/review`) });
  const start = useStartSession();

  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !q.data)
    return <ErrorState title="Review isn't available" message={(q.error as Error)?.message} action={<ButtonLink to={`/session/${sid}`}>Back to the session</ButtonLink>} />;

  const { session, parts, summary } = q.data;
  const correct = summary.sections.reduce((a, s) => a + s.correct, 0);
  const total = summary.sections.reduce((a, s) => a + s.total, 0);
  const toMark = summary.open_total - summary.open_marked;
  const weakest = [...summary.tasks].filter((t) => t.total > 0).sort((a, b) => a.correct / a.total - b.correct / b.total)[0];

  return (
    <div className="space-y-8">
      <div>
        <ButtonLink to="/history" variant="ghost" size="sm" className="-ml-3 mb-3">
          <ArrowLeft className="size-4" /> History
        </ButtonLink>
        <div className="flex flex-wrap items-center gap-2 text-sm text-slate-500">
          <Pill tone={session.kind === "drill" ? "slate" : "indigo"}>{session.kind === "drill" && session.mode === "timed" ? "Timed drill" : KIND_LABEL[session.kind]}</Pill>
          <span>{shortDate(session.completed_at ?? session.created_at)}</span>
          {session.status !== "submitted" && <Pill tone="amber">In progress</Pill>}
        </div>
        <h1 className="mt-2 text-[28px] leading-tight font-bold tracking-tight text-slate-900">{session.title}</h1>
        {session.kind === "practice_mock" && <p className="mt-2 text-sm text-slate-600">Use these results for practice and review. Benchmark progress is tracked from other forms.</p>}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="p-6 lg:col-span-2">
          <div className="flex flex-wrap items-start justify-between gap-6">
            <div>
              <div className="text-sm font-medium text-slate-500">Auto-marked questions</div>
              {total > 0 ? (
                <div className="mt-1 flex items-baseline gap-2">
                  <span className="text-4xl font-bold tracking-tight text-slate-900 tabular-nums">
                    {correct}
                    <span className="text-2xl text-slate-400">/{total}</span>
                  </span>
                  <span className="text-lg font-semibold text-slate-500">{pct(correct / total)}</span>
                </div>
              ) : (
                <div className="mt-1 text-lg font-semibold text-slate-400">None in this session</div>
              )}
            </div>
            {parts.some((p) => p.route) && (
              <div className="space-y-1.5">
                {parts
                  .filter((p) => p.route)
                  .map((p) => (
                    <div key={p.idx} className="flex items-center gap-2 text-sm">
                      <Route className="size-4 text-slate-400" />
                      <span className="text-slate-600">{SECTION[p.section].name} Module 2:</span>
                      <Pill tone={p.route === "upper" ? "emerald" : "amber"}>{p.route === "upper" ? "Harder version" : "Easier version"}</Pill>
                    </div>
                  ))}
              </div>
            )}
          </div>
          {summary.sections.length > 0 && (
            <div className="mt-6 grid gap-4 sm:grid-cols-2">
              {summary.sections.map((s) => (
                <div key={s.section}>
                  <div className="flex items-center justify-between text-sm">
                    <SectionBadge section={s.section} size="sm" />
                    <span className="font-semibold text-slate-700 tabular-nums">
                      {s.correct}/{s.total}
                    </span>
                  </div>
                  <ProgressBar value={s.total ? s.correct / s.total : 0} className="mt-2" barClass={SECTION[s.section].bar} />
                </div>
              ))}
            </div>
          )}
          <div className="mt-6 flex gap-2.5 rounded-xl bg-slate-50 px-4 py-3 text-[13px] leading-5 text-slate-500">
            <Info className="mt-0.5 size-4 shrink-0" />
            Practice results show your progress. They are not official TOEFL scores, and Bandwise does not convert them into band scores.
          </div>
        </Card>

        <Card className={cx("flex flex-col p-6", toMark > 0 && "border-indigo-200 bg-indigo-50/50")}>
          {session.kind === "daily" ? (
            <>
              <div className="font-semibold text-slate-900">Your next session</div>
              <p className="mt-1 flex-1 text-sm text-slate-600">Home shows when this skill is due again and how you did on fresh questions.</p>
              <ButtonLink className="mt-4" to="/">Back to home</ButtonLink>
            </>
          ) : toMark > 0 ? (
            <>
              <ClipboardCheck className="size-6 text-indigo-600" />
              <div className="mt-3 font-semibold text-slate-900">
                {toMark} {toMark === 1 ? "response" : "responses"} to mark
              </div>
              <p className="mt-1 flex-1 text-sm text-slate-600">Writing and speaking are self-marked: compare with the samples and choose a rubric level. It takes about a minute each.</p>
              <Button
                variant="brand"
                className="mt-4"
                onClick={() => document.querySelector("[data-open-task]")?.scrollIntoView({ behavior: "smooth", block: "start" })}
              >
                Start marking
              </Button>
            </>
          ) : (
            <>
              <div className="font-semibold text-slate-900">What next?</div>
              <p className="mt-1 flex-1 text-sm text-slate-600">
                {weakest
                  ? `Your lowest score this time was ${TASK_NAMES[weakest.task]} (${weakest.correct}/${weakest.total}). A short practice set will help.`
                  : "Keep the momentum going with another practice set."}
              </p>
              {weakest ? (
                <Button className="mt-4" loading={start.isPending} onClick={() => start.mutate({ kind: "drill", task: weakest.task, mode: "guided" })}>
                  <Play className="size-4" /> Practise {TASK_NAMES[weakest.task]}
                </Button>
              ) : (
                <ButtonLink className="mt-4" to="/practice">
                  Go to practice
                </ButtonLink>
              )}
            </>
          )}
        </Card>
      </div>

      {summary.tasks.length > 1 && (
        <Card className="overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold tracking-wider text-slate-500 uppercase">
              <tr>
                <th className="px-5 py-3">Task</th>
                <th className="px-5 py-3 text-right">Result</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {summary.tasks.map((t) => (
                <tr key={t.task}>
                  <td className="px-5 py-3">
                    <div className="flex items-center gap-2.5">
                      <span className={cx("size-2 rounded-full", SECTION[t.section].bar)} />
                      <span className="font-medium text-slate-900">{TASK_NAMES[t.task]}</span>
                    </div>
                  </td>
                  <td className="px-5 py-3 text-right text-slate-600 tabular-nums">
                    {t.total > 0 && `${t.correct}/${t.total} correct`}
                    {t.open_items > 0 &&
                      (t.self_count > 0 ? `Self-marked ${t.self_total}/${t.self_max}${t.self_count < t.open_items ? ` (${t.self_count} of ${t.open_items})` : ""}` : <span className="font-medium text-indigo-600">Not marked yet</span>)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <div className="space-y-4">
        <h2 className="text-lg font-semibold tracking-tight text-slate-900">Answers and explanations</h2>
        {parts.map((p, i) => (
          <PartPanel key={p.idx} part={p} sid={sid} defaultOpen={parts.length === 1 || i === 0 || p.groups.some((g) => ["email", "academic_discussion", "listen_repeat", "interview"].includes(g.task))} />
        ))}
      </div>
    </div>
  );
}

function PartPanel({ part, sid, defaultOpen }: { part: PartReview; sid: string; defaultOpen: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  const r = part.result;
  const isOpenTask = part.groups.some((g) => ["email", "academic_discussion", "listen_repeat", "interview"].includes(g.task));
  return (
    <Card className="overflow-hidden" {...(isOpenTask ? { "data-open-task": true } : {})}>
      <button onClick={() => setOpen((o) => !o)} className="flex w-full items-center gap-4 px-5 py-4 text-left hover:bg-slate-50" aria-expanded={open}>
        <SectionIcon section={part.section} size="sm" />
        <div className="min-w-0 flex-1">
          <div className="font-semibold text-slate-900">{part.label}</div>
          <div className="text-[13px] text-slate-500">
            {part.groups.length} {part.groups.length === 1 ? "set" : "sets"}
            {r && r.total > 0 && ` · ${r.correct}/${r.total} correct`}
            {r?.expired && " · time ran out"}
          </div>
        </div>
        <ChevronDown className={cx("size-5 text-slate-400 transition", open && "rotate-180")} />
      </button>
      {open && (
        <div className="space-y-10 border-t border-slate-100 bg-slate-50/50 px-4 py-6 sm:px-6">
          {part.groups.map((g) => (
            <ReviewGroup key={g.id} group={g} sessionId={sid} />
          ))}
        </div>
      )}
    </Card>
  );
}
