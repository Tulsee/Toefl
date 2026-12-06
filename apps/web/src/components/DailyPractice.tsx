import { CalendarDays, Play } from "lucide-react";
import { pct, shortDate } from "../lib/format";
import { useStartSession } from "../lib/hooks";
import { TASK_NAMES } from "../lib/sections";
import type { DailyPracticePlan } from "../lib/types";
import { Button, ButtonLink, Card, SectionBadge } from "./ui";

export function DailyPractice({ plan }: { plan: DailyPracticePlan }) {
  const start = useStartSession();
  const { status, focus, check, session_id: sessionId, next_due: nextDue, evidence } = plan;
  const description = {
    ready: check ? "Try fresh questions without hints to see what you remember." : "Learn one strategy, then try it on fresh questions.",
    active: "Your answers are saved. Pick up where you left off.",
    completed: "You’ve finished today’s session.",
    waiting: nextDue ? `Your next skill check is due ${shortDate(`${nextDue}T00:00:00`)}.` : "",
    unavailable: "You’ve used the fresh sets available for daily practice. You can still revisit skills in Practice.",
  }[status];

  return (
    <Card className="overflow-hidden border-indigo-200">
      <div className="flex flex-col gap-5 bg-indigo-50/60 p-5 sm:flex-row sm:items-center sm:justify-between sm:p-6">
        <div>
          <h2 className="flex items-center gap-2 text-xl font-semibold tracking-tight text-slate-900">
            <CalendarDays className="size-5 text-indigo-600" aria-hidden /> Today’s 10-minute practice
          </h2>
          {focus && (
            <div className="mt-3 flex flex-wrap items-center gap-x-2.5 gap-y-1">
              <SectionBadge section={focus.section} size="sm" />
              <span className="text-sm font-semibold text-slate-900">{focus.label}</span>
              <span className="text-sm text-slate-600">{TASK_NAMES[focus.task]}</span>
            </div>
          )}
          <p className="mt-2 text-sm text-slate-600">{description}</p>
          {start.isError && <p className="mt-2 text-sm text-rose-700" role="alert">{start.error.message}</p>}
        </div>
        {status === "ready" && (
          <Button className="shrink-0" loading={start.isPending} onClick={() => start.mutate({ kind: "daily" })}>
            <Play className="size-4" /> {check ? "Start skill check" : "Start daily practice"}
          </Button>
        )}
        {status === "active" && sessionId && <ButtonLink to={`/session/${sessionId}`}>Resume practice</ButtonLink>}
        {status === "completed" && sessionId && <ButtonLink to={`/review/${sessionId}`} variant="secondary">Review answers</ButtonLink>}
        {status === "unavailable" && <ButtonLink to="/practice" variant="secondary">Browse practice</ButtonLink>}
      </div>
      {evidence && (
        <div className="border-t border-indigo-100 px-5 py-4 sm:px-6">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <h3 className="text-sm font-semibold text-slate-900">Latest result · {evidence.focus.label} · {TASK_NAMES[evidence.focus.task]}</h3>
            <span className="text-xs text-slate-600">
              {evidence.next_due ? `Next review due ${shortDate(`${evidence.next_due}T00:00:00`)}` : "No fresh sets left for this skill"}
            </span>
          </div>
          <dl className="mt-2 flex flex-wrap gap-x-8 gap-y-2 text-sm">
            <div>
              <dt className="text-slate-500">{evidence.checks.length ? "Skill checks on fresh questions" : "Fresh questions"}</dt>
              <dd className="font-medium text-slate-900">
                {evidence.checks.length ? compareScores(evidence.checks) : scoreText(evidence.latest)}
              </dd>
            </div>
            <div>
              <dt className="text-slate-500">Fresh questions in timed sections</dt>
              <dd className="font-medium text-slate-900">
                {evidence.timed_sections.length ? compareScores(evidence.timed_sections) : "No results yet"}
              </dd>
            </div>
          </dl>
        </div>
      )}
    </Card>
  );
}

type Score = { correct: number; total: number };

function scoreText({ correct, total }: Score): string {
  return `${correct}/${total} (${pct(correct / total)})`;
}

function compareScores([latest, previous]: Score[]): string {
  return previous ? `${scoreText(latest)} · previously ${scoreText(previous)}` : scoreText(latest);
}
