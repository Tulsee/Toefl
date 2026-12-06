import { BookA, Dumbbell, Play, Scale } from "lucide-react";
import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { PracticeMode } from "../components/PracticeMode";
import { Button, Card, cx, ErrorState, FullPageSpinner, Notice, PageHeader } from "../components/ui";
import { useDashboard, useStartSession } from "../lib/hooks";
import type { Mode } from "../lib/types";

const TABS = [
  { to: "/vocabulary-grammar", label: "Word list", icon: BookA, end: true },
  { to: "/vocabulary-grammar/grammar", label: "Grammar rules", icon: Scale, end: false },
  { to: "/vocabulary-grammar/practice", label: "Practice drills", icon: Dumbbell, end: true },
];

/** Shell for the word list, the grammar rule book and the drills. */
export function VocabularyGrammar() {
  return (
    <div>
      <PageHeader
        title="Vocabulary & Grammar"
        subtitle="Learn words with their meanings and examples, read every grammar rule with the mistakes learners make most, then practise both."
      />
      <nav aria-label="Vocabulary and grammar" className="-mx-1 mb-8 flex gap-1 overflow-x-auto px-1 pb-1">
        {TABS.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            end={tab.end}
            className={({ isActive }) =>
              cx(
                "inline-flex shrink-0 items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition",
                isActive ? "bg-white text-slate-900 shadow-sm ring-1 ring-slate-200" : "text-slate-500 hover:bg-white/70 hover:text-slate-900",
              )
            }
          >
            <tab.icon className="size-4" aria-hidden /> {tab.label}
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </div>
  );
}

const DRILLS = [
  {
    task: "academic_passage", skill: "vocabulary", title: "Vocabulary in context", action: "Start vocabulary",
    description: "Use clues in short passages to work out the meaning of unfamiliar words and phrases.",
  },
  {
    task: "complete_words", skill: undefined, title: "Complete the Words", action: "Start word completion",
    description: "Fill in missing letters to practise spelling, word forms, and common word combinations.",
  },
  {
    task: "build_sentence", skill: undefined, title: "Build a Sentence", action: "Start grammar",
    description: "Arrange word groups to practise word order, questions, clauses, modifiers, and agreement.",
  },
] as const;

export function PracticeDrills() {
  const dashboard = useDashboard();
  const start = useStartSession();
  const [mode, setMode] = useState<Mode>("guided");

  if (dashboard.isLoading) return <FullPageSpinner />;
  const data = dashboard.data;
  if (!data) return <ErrorState title="Practice couldn't load" message={dashboard.error?.message} action={<Button onClick={() => dashboard.refetch()}>Try again</Button>} />;

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-slate-600">Get answer explanations in Practice mode or work against a countdown in Test mode.</p>
        <PracticeMode mode={mode} onChange={setMode} />
      </div>
      {start.isError && <Notice tone="error" className="mb-5">{start.error.message}</Notice>}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {DRILLS.map(({ task, skill, title, action, description }) => {
          const available = data.tasks.find((stats) => stats.task === task)?.available ?? 0;
          const starting = start.isPending && start.variables?.kind === "drill" && start.variables.task === task;
          return (
            <Card key={task} className="flex flex-col p-5">
              <h2 className="text-lg font-semibold text-slate-900">{title}</h2>
              <p className="mt-2 mb-5 flex-1 text-sm leading-6 text-slate-600">{description}</p>
              <Button
                className="self-start"
                disabled={start.isPending || !available}
                loading={starting}
                onClick={() => start.mutate({ kind: "drill", task, mode, skill })}
              >
                <Play className="size-4" aria-hidden /> {available ? action : "No content yet"}
              </Button>
            </Card>
          );
        })}
      </div>
      <p className="mt-6 text-sm text-slate-500">
        New words in a passage? Look them up in the <Link to="/vocabulary-grammar" className="font-semibold text-indigo-700 underline">word list</Link>.
        Unsure why a sentence order is wrong? Read the <Link to="/vocabulary-grammar/grammar" className="font-semibold text-indigo-700 underline">grammar rules</Link>.
      </p>
    </div>
  );
}
