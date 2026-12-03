import { BookOpen, Clock, GraduationCap, Play, Timer } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { DraftQueue } from "../components/DraftQueue";
import { Button, Card, cx, FullPageSpinner, PageHeader, Pill, Segmented, SectionIcon } from "../components/ui";
import { api } from "../lib/api";
import { pct, relativeDay } from "../lib/format";
import { useBootstrap, useDashboard, useStartSession } from "../lib/hooks";
import { SECTION, SECTION_ORDER } from "../lib/sections";
import type { Mode, SectionId, TaskInfo, TaskStats } from "../lib/types";

type PracticeFilters = { task: string; levels: string[]; skills: string[] };

export function Practice() {
  const boot = useBootstrap();
  const dash = useDashboard();
  const start = useStartSession();
  const filters = useQuery({ queryKey: ["practice-filters"], queryFn: () => api.get<PracticeFilters[]>("/practice/filters") });
  const [mode, setMode] = useState<Mode>("guided");
  const [filter, setFilter] = useState<SectionId | "all">("all");

  if (!boot.data || dash.isLoading) return <FullPageSpinner />;
  const stats = Object.fromEntries((dash.data?.tasks ?? []).map((t) => [t.task, t])) as Record<string, TaskStats>;
  const sections = filter === "all" ? SECTION_ORDER : [filter];
  const timedSections = dash.data?.evidence.timed_sections ?? {};

  return (
    <div>
      <PageHeader title="Practice" subtitle="Pick a task to drill. Practice mode explains every answer straight away; test mode is timed, like the real exam." />
      <DraftQueue tasks={boot.data.profile.tasks} />
      {(filter === "all" || filter === "writing") && (
        <Card className="mb-5 flex flex-wrap items-center justify-between gap-3 p-4">
          <div>
            <p className="font-semibold text-slate-900">New sentence drills</p>
            <p className="mt-1 text-sm text-slate-600">Generate fresh indirect-question exercises locally.</p>
          </div>
          <Button variant="secondary" disabled={start.isPending} onClick={() => start.mutate({ kind: "generated" })}>
            Generate practice
          </Button>
        </Card>
      )}

      <div className="sticky top-[104px] z-10 -mx-2 mb-8 flex flex-col gap-3 rounded-2xl bg-slate-50/90 px-2 py-2 backdrop-blur sm:flex-row sm:items-center sm:justify-between lg:top-0">
        <div className="flex flex-wrap gap-1.5">
          {(["all", ...SECTION_ORDER] as const).map((s) => (
            <button
              key={s}
              onClick={() => setFilter(s)}
              className={cx(
                "rounded-full px-3.5 py-1.5 text-sm font-semibold transition",
                filter === s ? "bg-slate-900 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200 hover:ring-slate-300",
              )}
            >
              {s === "all" ? "All skills" : SECTION[s].name}
            </button>
          ))}
        </div>
        <Segmented
          label="Practice mode"
          value={mode}
          onChange={setMode}
          options={[
            { value: "guided", label: <><GraduationCap className="size-4" /> Practice</> },
            { value: "timed", label: <><Timer className="size-4" /> Test</> },
          ]}
        />
      </div>

      {start.isError && <p className="mb-4 rounded-xl bg-rose-50 px-4 py-3 text-sm text-rose-700">{(start.error as Error).message}</p>}

      <div className="space-y-12">
        {sections.map((section) => {
          const info = boot.data.profile.sections.find((s) => s.id === section)!;
          const tasks = boot.data.profile.tasks.filter((t) => t.section === section);
          return (
            <section key={section}>
              <div className="mb-4 flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <SectionIcon section={section} />
                  <div>
                    <h2 className="text-lg font-semibold tracking-tight text-slate-900">{info.name}</h2>
                    <p className="text-sm text-slate-500">
                      {info.summary} Up to {info.max_minutes} min on test day.
                    </p>
                  </div>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  loading={start.isPending && start.variables?.kind === "section" && start.variables.section === section}
                  onClick={() => start.mutate({ kind: "section", section })}
                >
                  <Clock className="size-3.5" /> Timed section test
                  {timedSections[section] ? <span className="ml-1 text-slate-400">· {timedSections[section]} done</span> : null}
                </Button>
              </div>
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
                {tasks.map((t) => (
                  <TaskCard
                    key={t.id}
                    task={t}
                    stats={stats[t.id]}
                    mode={mode}
                    loading={start.isPending && start.variables?.kind === "drill" && start.variables.task === t.id}
                      filters={filters.data?.find((options) => options.task === t.id)}
                      onStart={(level, skill) => start.mutate({ kind: "drill", task: t.id, mode, level, skill })}
                  />
                ))}
              </div>
            </section>
          );
        })}
      </div>
    </div>
  );
}

function TaskCard({ task, stats, mode, loading, filters, onStart }: {
  task: TaskInfo; stats?: TaskStats; mode: Mode; loading: boolean; filters?: PracticeFilters;
  onStart: (level?: string, skill?: string) => void;
}) {
  const [level, setLevel] = useState("");
  const [skill, setSkill] = useState("");
  const sec = SECTION[task.section];
  const open = task.kind === "open";
  const value = open ? (stats?.self_avg != null && stats.self_scale ? stats.self_avg / stats.self_scale : null) : stats?.accuracy ?? null;
  const empty = (stats?.available ?? 0) === 0;
  return (
    <Card className="group flex flex-col p-5 transition hover:shadow-md">
      <div className="flex items-start justify-between gap-3">
        <h3 className="text-[15.5px] leading-snug font-semibold text-slate-900">{task.name}</h3>
        {open ? <Pill tone="indigo">Self-marked</Pill> : <Pill>Auto-marked</Pill>}
      </div>
      {filters && (
        <div className="mt-3 flex flex-wrap gap-2">
          <select aria-label={`Difficulty for ${task.name}`} className="max-w-full rounded-lg border border-slate-200 px-2 py-1 text-xs"
            value={filters.levels.includes(level) ? level : ""} onChange={(event) => setLevel(event.target.value)}>
            <option value="">Any difficulty</option>
            {filters.levels.map((value) => <option key={value}>{value}</option>)}
          </select>
          {filters.skills.length > 0 && (
            <select aria-label={`Subskill for ${task.name}`} className="max-w-full rounded-lg border border-slate-200 px-2 py-1 text-xs"
              value={filters.skills.includes(skill) ? skill : ""} onChange={(event) => setSkill(event.target.value)}>
              <option value="">Any subskill</option>
              {filters.skills.map((value) => <option key={value} value={value}>{value.replaceAll("_", " ")}</option>)}
            </select>
          )}
        </div>
      )}
      <p className="mt-1.5 text-sm leading-6 text-slate-500">{task.short}</p>
      <div className="mt-3 flex flex-wrap gap-1">
        {task.skills.slice(0, 4).map((s) => (
          <span key={s} className={cx("rounded-md px-1.5 py-0.5 text-[11px] font-medium", sec.soft, sec.text)}>
            {s}
          </span>
        ))}
      </div>
      <div className="mt-4 grid grid-cols-3 gap-2 border-t border-slate-100 pt-4 text-center">
        <Metric label={open ? "Avg mark" : "Accuracy"} value={open ? (stats?.self_avg != null ? `${stats.self_avg.toFixed(1)}/${stats.self_scale}` : "–") : pct(value)} tone={value} />
        <Metric label="Sessions" value={String(stats?.sessions ?? 0)} />
        <Metric label="New sets" value={`${stats?.unseen ?? 0}/${stats?.available ?? 0}`} />
      </div>
      <div className="mt-4 flex items-center gap-2">
        <Button className="flex-1" variant={mode === "guided" ? "primary" : "secondary"}
          onClick={() => onStart(filters?.levels.includes(level) ? level : undefined, filters?.skills.includes(skill) ? skill : undefined)}
          loading={loading} disabled={empty}>
          <Play className="size-4" /> {empty ? "No content yet" : mode === "guided" ? "Practise" : "Start timed"}
        </Button>
        <Link to={`/learn/${task.id}`} className="grid size-10 place-items-center rounded-xl text-slate-500 ring-1 ring-slate-200 transition hover:bg-slate-50 hover:text-slate-900" aria-label={`Strategy guide for ${task.name}`} title="Strategy guide">
          <BookOpen className="size-4" />
        </Link>
      </div>
      {stats?.last_practised && <div className="mt-2 text-center text-[11px] text-slate-400">Last practised {relativeDay(stats.last_practised).toLowerCase()}</div>}
    </Card>
  );
}

function Metric({ label, value, tone }: { label: string; value: string; tone?: number | null }) {
  return (
    <div>
      <div
        className={cx(
          "text-[15px] font-bold tabular-nums",
          tone == null ? "text-slate-900" : tone >= 0.8 ? "text-emerald-600" : tone >= 0.6 ? "text-amber-600" : "text-rose-600",
        )}
      >
        {value}
      </div>
      <div className="text-[11px] text-slate-500">{label}</div>
    </div>
  );
}
