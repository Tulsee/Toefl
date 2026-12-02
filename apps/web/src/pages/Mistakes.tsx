import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, ListRestart } from "lucide-react";
import { Button, ButtonLink, Card, EmptyState, ErrorState, FullPageSpinner, PageHeader, Pill, SectionBadge } from "../components/ui";
import { api } from "../lib/api";
import { useStartSession } from "../lib/hooks";
import { TASK_NAMES } from "../lib/sections";
import type { SectionId, TaskId } from "../lib/types";

type Mistake = {
  item_key: string;
  session_id: string;
  task: TaskId;
  section: SectionId;
  title: string;
  prompt: string;
  skill: string | null;
  evidence: string[];
  explanation: string;
  has_unseen: boolean;
};

export function Mistakes() {
  const query = useQuery({ queryKey: ["mistakes"], queryFn: () => api.get<Mistake[]>("/mistakes") });
  const queryClient = useQueryClient();
  const markReviewed = useMutation({
    mutationFn: ({ session_id, item_key }: Mistake) => api.post("/mistakes/review", { session_id, item_key }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["mistakes"] }),
  });
  const start = useStartSession();
  if (query.isLoading) return <FullPageSpinner />;
  if (query.isError) return <ErrorState title="Couldn't load mistakes" message={query.error.message} />;
  const mistakes = query.data ?? [];

  return (
    <div className="space-y-6">
      <PageHeader title="Review your mistakes" subtitle="Revisit questions you missed and practise the same skill on fresh material." />
      {start.isError && <p role="alert" className="text-sm text-rose-700">{start.error.message}</p>}
      {markReviewed.isError && <p role="alert" className="text-sm text-rose-700">{markReviewed.error.message}</p>}
      {!mistakes.length && (
        <EmptyState icon={<ListRestart className="size-8" />} title="No missed answers to review"
          action={<ButtonLink to="/practice">Open practice</ButtonLink>}>
          Missed answers from completed sessions appear here.
        </EmptyState>
      )}
      {mistakes.map((mistake) => (
        <Card key={mistake.item_key} className="space-y-3 p-5">
          <div className="flex flex-wrap items-center gap-2">
            <SectionBadge section={mistake.section} size="sm" label={TASK_NAMES[mistake.task]} />
            {mistake.skill && <Pill>{mistake.skill.replaceAll("_", " ")}</Pill>}
          </div>
          <h2 className="font-semibold text-slate-900">{mistake.title}</h2>
          <p className="text-sm font-medium text-slate-700">{mistake.prompt}</p>
          {mistake.explanation && <p className="text-sm leading-6 text-slate-600">{mistake.explanation}</p>}
          {mistake.evidence.map((quote, index) => (
            <blockquote key={index} className="border-l-2 border-indigo-200 pl-3 text-sm text-slate-600">{quote}</blockquote>
          ))}
          <div className="flex flex-wrap items-center gap-2">
            <ButtonLink to={`/review/${mistake.session_id}`} variant="secondary">Review attempt</ButtonLink>
            <ButtonLink to={`/learn/${mistake.task}`} variant="ghost"><BookOpen className="size-4" /> Task guide</ButtonLink>
            <Button variant="ghost" disabled={markReviewed.isPending} onClick={() => markReviewed.mutate(mistake)}>Mark reviewed</Button>
            {mistake.has_unseen ? (
              <Button disabled={start.isPending} onClick={() => start.mutate({
                kind: "drill", task: mistake.task, mode: "guided", skill: mistake.skill ?? undefined, unseen_only: true,
              })}>Try a fresh set</Button>
            ) : <span className="text-xs text-slate-500">No unseen sets for this skill yet.</span>}
          </div>
        </Card>
      ))}
    </div>
  );
}
