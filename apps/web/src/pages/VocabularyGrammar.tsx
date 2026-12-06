import { Play } from "lucide-react";
import { useState } from "react";
import { PracticeMode } from "../components/PracticeMode";
import { Button, Card, ErrorState, FullPageSpinner, Notice, PageHeader } from "../components/ui";
import { useDashboard, useStartSession } from "../lib/hooks";
import type { Mode } from "../lib/types";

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

export function VocabularyGrammar() {
  const dashboard = useDashboard();
  const start = useStartSession();
  const [mode, setMode] = useState<Mode>("guided");

  if (dashboard.isLoading) return <FullPageSpinner />;
  const data = dashboard.data;
  if (!data) return <ErrorState title="Practice couldn't load" message={dashboard.error?.message} action={<Button onClick={() => dashboard.refetch()}>Try again</Button>} />;

  return (
    <div>
      <PageHeader title="Vocabulary & Grammar" subtitle="Get answer explanations in Practice mode or work against a countdown in Test mode." />
      <div className="mb-6 flex">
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
    </div>
  );
}
