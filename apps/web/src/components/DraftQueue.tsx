import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { TASK_NAMES } from "../lib/sections";
import type { TaskId, TaskInfo } from "../lib/types";
import { Button, Card, Pill } from "./ui";

type DraftJob = {
  id: string;
  task: TaskId;
  level: string;
  topic: string;
  status: "running" | "ready" | "failed";
  detail: string | null;
};

export function DraftQueue({ tasks }: { tasks: TaskInfo[] }) {
  const cache = useQueryClient();
  const [task, setTask] = useState<TaskId>("academic_passage");
  const [level, setLevel] = useState("C1");
  const [topic, setTopic] = useState("");
  const jobs = useQuery({
    queryKey: ["drafts"],
    queryFn: () => api.get<DraftJob[]>("/drafts"),
    refetchInterval: (query) => query.state.data?.some((job) => job.status === "running") ? 2500 : false,
  });
  const latestReady = jobs.data?.find((job) => job.status === "ready")?.id;
  useEffect(() => {
    if (!latestReady) return;
    void cache.invalidateQueries({ queryKey: ["practice-filters"] });
    void cache.invalidateQueries({ queryKey: ["content-status"] });
    void cache.invalidateQueries({ queryKey: ["bootstrap"] });
  }, [cache, latestReady]);

  const request = useMutation({
    mutationFn: () => api.post<{ id: string }>("/drafts", { task, level, topic }),
    onSuccess: () => {
      setTopic("");
      void cache.invalidateQueries({ queryKey: ["drafts"] });
    },
  });
  const running = jobs.data?.some((job) => job.status === "running");
  const inputClass = "mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm";

  return (
    <Card className="mb-5 p-4">
      <details>
        <summary className="cursor-pointer font-semibold text-slate-900">Draft new questions with a local model</summary>
        <p className="mt-2 text-sm text-slate-600">Keep Ollama running with an installed model. New drafts enter your practice question bank automatically.</p>
        <form className="mt-4 grid gap-3 sm:grid-cols-[1fr_7rem] lg:grid-cols-[1fr_7rem_1fr_auto]"
          onSubmit={(event) => {
            event.preventDefault();
            if (!running && !request.isPending && topic.trim()) request.mutate();
          }}>
          <label className="text-sm text-slate-700">Task
            <select className={inputClass} value={task} onChange={(event) => setTask(event.target.value as TaskId)}>
              {tasks.map((info) => <option key={info.id} value={info.id}>{info.name}</option>)}
            </select>
          </label>
          <label className="text-sm text-slate-700">Difficulty
            <select className={inputClass} value={level} onChange={(event) => setLevel(event.target.value)}>
              {["B1", "B2", "C1", "C2"].map((band) => <option key={band}>{band}</option>)}
            </select>
          </label>
          <label className="text-sm text-slate-700">Topic
            <input className={inputClass} value={topic} maxLength={120} required onChange={(event) => setTopic(event.target.value)}
              placeholder="Campus study spaces" />
          </label>
          <Button type="submit" variant="secondary" className="self-end"
            loading={request.isPending} disabled={running || !topic.trim()}>
            Create draft
          </Button>
        </form>
        {(request.isError || jobs.isError) && (
          <p className="mt-3 text-sm text-rose-700" role="alert">{request.error?.message ?? jobs.error?.message}</p>
        )}
        <ul className="mt-3 divide-y divide-slate-100" aria-live="polite">
          {(jobs.data ?? []).map((job) => (
            <li className="flex flex-wrap items-start gap-x-3 gap-y-1 py-2 text-sm text-slate-700" key={job.id}>
              <Pill tone={job.status === "ready" ? "emerald" : job.status === "failed" ? "amber" : "slate"}>
                {job.status === "ready" ? "Added to practice" : job.status === "failed" ? "Failed" : "Generating"}
              </Pill>
              <span>{TASK_NAMES[job.task]} · {job.level} · {job.topic}</span>
              <span className="basis-full text-xs text-slate-500">
                {job.status === "ready" ? "Available as draft content in practice for this task."
                  : job.detail ?? "Local drafting may take several minutes. You can continue studying."}
              </span>
            </li>
          ))}
        </ul>
      </details>
    </Card>
  );
}
