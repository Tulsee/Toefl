import { ArrowRight, ArrowUpRight, CalendarDays, CircleCheck, ClipboardCheck, Flame, Play, Sparkles, Target, Trophy } from "lucide-react";
import { Link } from "react-router-dom";
import { DailyPractice } from "../components/DailyPractice";
import { InstallButton } from "../components/InstallButton";
import { Button, ButtonLink, Card, cx, ErrorState, FullPageSpinner, ProgressBar, SectionBadge, SectionIcon, StatCard } from "../components/ui";
import { daysUntil, greeting, pct, relativeDay } from "../lib/format";
import { useDashboard, useStartSession } from "../lib/hooks";
import { SECTION, TASK_NAMES } from "../lib/sections";
import type { Dashboard as DashboardData, SessionSummary } from "../lib/types";

export function Dashboard() {
  const q = useDashboard();
  const start = useStartSession();
  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !q.data) return <ErrorState title="Couldn't load your dashboard" message={(q.error as Error)?.message} />;
  const d = q.data;
  const s = d.settings;
  const days = daysUntil(s.exam_date);
  const otherActive = d.active_sessions.filter((session) => session.kind !== "daily");
  const noDiagnostic = !d.evidence.diagnostic && !d.active_sessions.some((a) => a.kind === "diagnostic");

  return (
    <div className="space-y-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-[28px] leading-tight font-bold tracking-tight text-slate-900">
            {greeting()}
            {s.name ? `, ${s.name}` : ""}
          </h1>
          <p className="mt-1.5 text-[15px] text-slate-500">
            {days !== null && days > 0 ? (
              <>
                <strong className="font-semibold text-slate-700">{days} days</strong> until your exam. Here's what to work on today.
              </>
            ) : (
              "Here's what to work on today."
            )}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <InstallButton />
          <ButtonLink to="/practice" variant="secondary">
            Browse all practice <ArrowRight className="size-4" />
          </ButtonLink>
        </div>
      </div>

      <DailyPractice plan={d.daily_practice} />

      {otherActive.length > 0 && <ContinueCard session={otherActive[0]} more={otherActive.length - 1} />}

      {noDiagnostic && <DiagnosticHero />}

      <section>
        <SectionTitle icon={<Sparkles className="size-4 text-indigo-500" />} title="Recommended for you" subtitle="Chosen from your accuracy, your self-marks and what you haven't practised yet." />
        <div className="grid gap-4 md:grid-cols-3">
          {d.recommendations.map((r, i) => {
            const sec = SECTION[r.section];
            return (
              <Card key={r.task} className="group flex flex-col p-5 transition hover:-translate-y-0.5 hover:shadow-md">
                <div className="flex items-center justify-between">
                  <SectionIcon section={r.section} size="sm" />
                  {i === 0 && <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">Top pick</span>}
                </div>
                <div className={cx("mt-4 text-xs font-semibold tracking-wider uppercase", sec.text)}>{sec.name}</div>
                <div className="mt-0.5 text-[16px] font-semibold text-slate-900">{TASK_NAMES[r.task]}</div>
                <p className="mt-1.5 flex-1 text-sm leading-6 text-slate-500">{r.reason}</p>
                <Button className="mt-4 w-full" variant={i === 0 ? "primary" : "secondary"} loading={start.isPending && start.variables?.kind === "drill" && start.variables.task === r.task} onClick={() => start.mutate({ kind: "drill", task: r.task, mode: "guided" })}>
                  <Play className="size-4" /> Practise now
                </Button>
              </Card>
            );
          })}
        </div>
        {start.isError && <p className="mt-3 text-sm text-rose-600">{(start.error as Error).message}</p>}
      </section>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Questions answered" value={d.totals.questions} icon={<CircleCheck className="size-4 text-slate-400" />} hint="Includes self-marked responses" />
        <StatCard
          label="Accuracy"
          value={pct(d.totals.accuracy)}
          icon={<Target className="size-4 text-slate-400" />}
          hint={d.totals.recent_accuracy !== null ? <>Recent: {pct(d.totals.recent_accuracy)}</> : "Answer a few questions to see this"}
        />
        <StatCard label="Study streak" value={<>{d.totals.streak_days} <span className="text-base font-semibold text-slate-400">{d.totals.streak_days === 1 ? "day" : "days"}</span></>} icon={<Flame className="size-4 text-orange-400" />} hint="Practise daily to keep it going" />
        <StatCard label="Sessions completed" value={d.totals.sessions_completed} icon={<Trophy className="size-4 text-amber-400" />} hint="Drills, section tests and full tests" />
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <SectionsCard d={d} />
        <ReadinessCard d={d} />
      </div>

      <RecentCard sessions={d.recent_sessions} />
    </div>
  );
}

function SectionTitle({ icon, title, subtitle, action }: { icon?: React.ReactNode; title: string; subtitle?: string; action?: React.ReactNode }) {
  return (
    <div className="mb-4 flex items-end justify-between gap-4">
      <div>
        <h2 className="flex items-center gap-2 text-lg font-semibold tracking-tight text-slate-900">
          {icon}
          {title}
        </h2>
        {subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

function ContinueCard({ session, more }: { session: SessionSummary; more: number }) {
  const section = session.sections[0] ?? "reading";
  return (
    <Card className="flex flex-col gap-4 border-indigo-200 bg-linear-to-r from-indigo-50 to-white p-5 sm:flex-row sm:items-center">
      <SectionIcon section={section} />
      <div className="min-w-0 flex-1">
        <div className="text-xs font-semibold tracking-wider text-indigo-600 uppercase">Continue where you left off</div>
        <div className="mt-0.5 font-semibold text-slate-900">{session.title}</div>
        <div className="text-sm text-slate-500">
          {session.parts_done} of {session.parts_total} parts done · started {relativeDay(session.created_at).toLowerCase()}
          {more > 0 && ` · ${more} more unfinished`}
        </div>
      </div>
      <ButtonLink to={`/session/${session.id}`} variant="brand">
        Resume <ArrowRight className="size-4" />
      </ButtonLink>
    </Card>
  );
}

function DiagnosticHero() {
  const start = useStartSession();
  return (
    <div className="relative overflow-hidden rounded-3xl bg-slate-900 p-7 text-white shadow-xl sm:p-9">
      <div className="absolute -top-24 -right-20 size-72 rounded-full bg-indigo-500/30 blur-3xl" aria-hidden />
      <div className="absolute -bottom-28 left-1/3 size-72 rounded-full bg-violet-500/20 blur-3xl" aria-hidden />
      <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="max-w-xl">
          <div className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-indigo-200 ring-1 ring-white/15">
            <ClipboardCheck className="size-3.5" /> Recommended first step
          </div>
          <h2 className="mt-3 text-2xl font-bold tracking-tight sm:text-[28px]">Take the starting diagnostic</h2>
          <p className="mt-2 text-[15px] leading-7 text-slate-300">
            About 35 minutes across all four skills, in the real section order, with adaptive Reading and Listening. Your results set your first study plan.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            {(["reading", "listening", "writing", "speaking"] as const).map((s) => (
              <span key={s} className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-1 text-xs font-medium text-white/90">
                <span className={cx("size-1.5 rounded-full", SECTION[s].bar)} /> {SECTION[s].name}
              </span>
            ))}
          </div>
        </div>
        <div className="flex flex-col gap-2 sm:flex-row lg:flex-col">
          <Button size="lg" variant="light" loading={start.isPending} onClick={() => start.mutate({ kind: "form", form_id: "diagnostic-a" })}>
            Start diagnostic <ArrowRight className="size-4" />
          </Button>
          <Link to="/tests" className="text-center text-sm font-medium text-slate-300 hover:text-white">
            What's in it?
          </Link>
        </div>
      </div>
      {start.isError && <p className="relative mt-4 text-sm text-rose-300">{(start.error as Error).message}</p>}
    </div>
  );
}

function SectionsCard({ d }: { d: DashboardData }) {
  return (
    <Card className="p-6">
      <SectionTitle title="Skills overview" subtitle="Accuracy on auto-marked questions, and your self-marks on speaking and writing." action={<Link to="/practice" className="text-sm font-semibold text-indigo-600 hover:text-indigo-500">Practise</Link>} />
      <div className="space-y-5">
        {d.sections.map((s) => {
          const sec = SECTION[s.section];
          const tasks = d.tasks.filter((t) => t.section === s.section);
          const value = s.accuracy ?? s.self_ratio;
          return (
            <div key={s.section}>
              <div className="flex items-center justify-between gap-3">
                <SectionBadge section={s.section} />
                <div className="text-right text-sm">
                  <span className="font-semibold text-slate-900 tabular-nums">{value === null ? "No data yet" : pct(value)}</span>
                  <span className="ml-2 text-slate-400">
                    {s.practised_tasks}/{s.task_count} tasks tried
                  </span>
                </div>
              </div>
              <ProgressBar value={value} className="mt-2" barClass={sec.bar} label={`${sec.name} accuracy`} />
              <div className="mt-2 flex flex-wrap gap-1.5">
                {tasks.map((t) => {
                  const v = t.kind === "open" ? (t.self_avg !== null && t.self_scale ? t.self_avg / t.self_scale : null) : t.accuracy;
                  return (
                    <span
                      key={t.task}
                      title={`${t.name}: ${v === null ? "not practised" : pct(v)}`}
                      className={cx(
                        "rounded-md px-2 py-0.5 text-[11px] font-medium",
                        v === null ? "bg-slate-100 text-slate-400" : v >= 0.8 ? "bg-emerald-50 text-emerald-700" : v >= 0.6 ? "bg-amber-50 text-amber-700" : "bg-rose-50 text-rose-700",
                      )}
                    >
                      {t.name.replace(/^(Listen to an?|Listen and|Read in|Read an|Write for an|Write an|Take an)\s/i, "")}
                    </span>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}

function ReadinessCard({ d }: { d: DashboardData }) {
  const e = d.evidence;
  const timed = Object.values(e.timed_sections).reduce((a, b) => a + (b ?? 0), 0);
  const steps = [
    { done: !!e.diagnostic, label: "Starting diagnostic", detail: e.diagnostic ? `Completed ${relativeDay(e.diagnostic.completed_at).toLowerCase()}` : "Not taken yet", to: e.diagnostic ? `/review/${e.diagnostic.id}` : "/tests" },
    { done: timed >= 4, label: "Timed section tests", detail: `${timed} completed · aim for one per section`, to: "/practice" },
    { done: e.mocks_completed >= e.mocks_required, label: "Reviewed benchmarks", detail: `${e.mocks_completed} of ${e.mocks_required} distinct mocks with work in every section in the last 30 days`, to: "/tests" },
  ];
  return (
    <Card className="p-6">
      <SectionTitle icon={<CalendarDays className="size-4 text-slate-400" />} title="Test readiness" subtitle="Evidence builds as you take timed tests." />
      <ol className="space-y-3">
        {steps.map((s, i) => (
          <li key={i}>
            <Link to={s.to} className="flex items-center gap-3 rounded-xl p-2.5 transition hover:bg-slate-50">
              <span className={cx("grid size-8 shrink-0 place-items-center rounded-full text-sm font-bold", s.done ? "bg-emerald-500 text-white" : "bg-slate-100 text-slate-500")}>
                {s.done ? <CircleCheck className="size-4" /> : i + 1}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-semibold text-slate-900">{s.label}</span>
                <span className="block text-[13px] text-slate-500">{s.detail}</span>
              </span>
              <ArrowUpRight className="size-4 text-slate-300" />
            </Link>
          </li>
        ))}
      </ol>
      <p className="mt-4 rounded-xl bg-slate-50 px-4 py-3 text-xs leading-5 text-slate-500">
        Bandwise does not predict official scores. Practice results show progress, and timed tests show readiness.
      </p>
    </Card>
  );
}

function RecentCard({ sessions }: { sessions: SessionSummary[] }) {
  return (
    <Card className="p-6">
      <SectionTitle title="Recent activity" action={<Link to="/history" className="text-sm font-semibold text-indigo-600 hover:text-indigo-500">View all</Link>} />
      {sessions.length === 0 ? (
        <p className="py-6 text-center text-sm text-slate-500">Your completed practice will appear here.</p>
      ) : (
        <div className="divide-y divide-slate-100">
          {sessions.slice(0, 5).map((s) => (
            <SessionRow key={s.id} s={s} />
          ))}
        </div>
      )}
    </Card>
  );
}

export function SessionRow({ s }: { s: SessionSummary }) {
  const section = s.sections[0] ?? "reading";
  const done = s.status === "submitted";
  const kindLabel = { daily: s.mode === "guided" ? "Daily practice" : "Daily skill check", drill: s.mode === "guided" ? "Practice" : "Timed drill", section: "Section test", diagnostic: "Diagnostic", mock: "Reviewed benchmark", practice_mock: "Full practice mock" }[s.kind];
  return (
    <Link to={done ? `/review/${s.id}` : `/session/${s.id}`} className="-mx-2 flex items-center gap-4 rounded-xl px-2 py-3 transition hover:bg-slate-50">
      <SectionIcon section={section} size="sm" />
      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-semibold text-slate-900">{s.title}</div>
        <div className="text-[13px] text-slate-500">
          {kindLabel} · {relativeDay(s.completed_at ?? s.created_at)}
        </div>
      </div>
      <div className="text-right">
        {done ? (
          <>
            {s.total > 0 && (
              <div className="text-sm font-semibold text-slate-900 tabular-nums">
                {s.correct}/{s.total}
              </div>
            )}
            {s.open_items > 0 && (
              <div className={cx("text-xs", s.self_marked >= s.open_items ? "text-slate-400" : "font-medium text-indigo-600")}>
                {s.self_marked >= s.open_items ? "Self-marked" : `${s.open_items - s.self_marked} to mark`}
              </div>
            )}
          </>
        ) : (
          <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs font-semibold text-amber-700">In progress</span>
        )}
      </div>
    </Link>
  );
}
