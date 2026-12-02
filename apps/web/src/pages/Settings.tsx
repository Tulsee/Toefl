import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CircleCheck, Download, RefreshCw, Trash2 } from "lucide-react";
import { useState } from "react";
import { MicCheck } from "../components/MicCheck";
import { Button, Card, Modal, Notice, PageHeader, Pill } from "../components/ui";
import { BRAND } from "../brand";
import { api } from "../lib/api";
import { cefr } from "../lib/format";
import { useBootstrap } from "../lib/hooks";
import type { Settings as SettingsData } from "../lib/types";

export const GOALS = [3, 3.5, 4, 4.5, 5, 5.5, 6];

export function GoalPicker({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  return (
    <div role="radiogroup" aria-label="Goal overall band" className="flex flex-wrap gap-2">
      {GOALS.map((g) => (
        <button
          key={g}
          type="button"
          role="radio"
          aria-checked={value === g}
          onClick={() => onChange(g)}
          className={
            value === g
              ? "flex h-14 w-16 flex-col items-center justify-center rounded-xl bg-slate-900 text-white shadow-sm"
              : "flex h-14 w-16 flex-col items-center justify-center rounded-xl bg-white text-slate-700 ring-1 ring-slate-200 hover:ring-slate-400"
          }
        >
          <span className="text-base font-bold tabular-nums">{g.toFixed(1)}</span>
          <span className={value === g ? "text-[10px] text-white/70" : "text-[10px] text-slate-400"}>{cefr(g)}</span>
        </button>
      ))}
    </div>
  );
}

export function Settings() {
  const boot = useBootstrap();
  const qc = useQueryClient();
  const s = boot.data!.settings;
  const [name, setName] = useState(s.name);
  const [goal, setGoal] = useState(s.goal_overall);
  const [examDate, setExamDate] = useState(s.exam_date ?? "");
  const [resetOpen, setResetOpen] = useState(false);
  const [confirmText, setConfirmText] = useState("");

  const save = useMutation({
    mutationFn: () => api.put<SettingsData>("/settings", { name, goal_overall: goal, exam_date: examDate || null }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["bootstrap"] });
      void qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });
  const reset = useMutation({
    mutationFn: () => api.post("/data/reset", { confirm: confirmText }),
    onSuccess: () => {
      setResetOpen(false);
      setConfirmText("");
      void qc.invalidateQueries();
    },
  });
  const status = useQuery({
    queryKey: ["content-status"],
    queryFn: () =>
      api.get<{
        packs: { id: string; title: string; version: string; groups: number }[];
        review_states: Record<string, number>;
        listening_groups_without_audio: number;
        profile: { id: string; name: string; verified: string };
      }>("/content/status"),
  });
  const reload = useMutation({
    mutationFn: () => api.post<{ skipped: { id: string; errors: string[] }[] }>("/content/reload"),
    onSuccess: () => void qc.invalidateQueries(),
  });

  const dirty = name !== s.name || goal !== s.goal_overall || (examDate || null) !== s.exam_date;

  return (
    <div className="max-w-3xl space-y-6">
      <PageHeader title="Settings" subtitle="Everything is stored on this computer. No account needed." />

      <Card className="p-6">
        <h2 className="font-semibold text-slate-900">Your plan</h2>
        <div className="mt-5 space-y-6">
          <div>
            <label htmlFor="name" className="text-sm font-semibold text-slate-700">
              What should we call you?
            </label>
            <input
              id="name"
              value={name}
              maxLength={60}
              onChange={(e) => setName(e.target.value)}
              placeholder="Your first name"
              className="mt-2 block w-full max-w-sm rounded-xl border-0 bg-white px-3.5 py-2.5 text-[15px] ring-1 ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-indigo-500 focus:outline-none"
            />
          </div>
          <div>
            <div className="text-sm font-semibold text-slate-700">Goal overall band</div>
            <p className="mb-2 text-sm text-slate-500">Check what your university or programme requires.</p>
            <GoalPicker value={goal} onChange={setGoal} />
          </div>
          <div>
            <label htmlFor="exam" className="text-sm font-semibold text-slate-700">
              Exam date <span className="font-normal text-slate-400">(optional)</span>
            </label>
            <input
              id="exam"
              type="date"
              value={examDate}
              onChange={(e) => setExamDate(e.target.value)}
              className="mt-2 block rounded-xl border-0 bg-white px-3.5 py-2.5 text-[15px] ring-1 ring-slate-300 focus:ring-2 focus:ring-indigo-500 focus:outline-none"
            />
          </div>
          <div className="flex items-center gap-3">
            <Button onClick={() => save.mutate()} disabled={!dirty} loading={save.isPending}>
              Save changes
            </Button>
            {save.isSuccess && !dirty && (
              <span className="inline-flex items-center gap-1 text-sm text-emerald-600">
                <CircleCheck className="size-4" /> Saved
              </span>
            )}
            {save.isError && <span className="text-sm text-rose-600">{(save.error as Error).message}</span>}
          </div>
        </div>
      </Card>

      <Card className="p-6">
        <h2 className="font-semibold text-slate-900">Audio check</h2>
        <p className="mt-1 mb-5 text-sm text-slate-500">Test your speakers and microphone before a speaking task.</p>
        <MicCheck />
      </Card>

      <Card className="p-6">
        <h2 className="font-semibold text-slate-900">Your data</h2>
        <p className="mt-1 text-sm text-slate-500">Your answers, recordings and progress are saved only in the data folder on this computer.</p>
        <div className="mt-5 flex flex-wrap gap-2">
          <a href="/api/data/export" download className="inline-flex h-10 items-center gap-2 rounded-xl bg-white px-4 text-sm font-semibold text-slate-900 shadow-xs ring-1 ring-slate-200 ring-inset hover:bg-slate-50">
            <Download className="size-4" /> Export my data
          </a>
          <Button variant="secondary" className="text-rose-600" onClick={() => setResetOpen(true)}>
            <Trash2 className="size-4" /> Reset progress
          </Button>
        </div>
      </Card>

      <Card className="p-6">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="font-semibold text-slate-900">Content</h2>
            <p className="mt-1 text-sm text-slate-500">Question packs installed on this computer.</p>
          </div>
          <Button variant="ghost" size="sm" onClick={() => reload.mutate()} loading={reload.isPending}>
            <RefreshCw className="size-3.5" /> Reload
          </Button>
        </div>
        {reload.isError && <p role="alert" className="mt-3 text-sm text-rose-700">{reload.error.message}</p>}
        {reload.data && reload.data.skipped.length > 0 && (
          <div role="status" className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
            <p className="font-medium">Some packs could not be updated.</p>
            <ul className="mt-1 list-disc pl-5">
              {reload.data.skipped.map((pack) => (
                <li key={pack.id}>{pack.id} — {pack.errors.join(" · ")}</li>
              ))}
            </ul>
          </div>
        )}
        {status.data && (
          <div className="mt-4 space-y-3 text-sm">
            {status.data.packs.map((p) => (
              <div key={p.id} className="flex items-center justify-between rounded-xl bg-slate-50 px-4 py-2.5">
                <span className="font-medium text-slate-800">{p.title}</span>
                <span className="text-slate-500">
                  v{p.version} · {p.groups} sets
                </span>
              </div>
            ))}
            <div className="flex flex-wrap gap-2">
              {Object.entries(status.data.review_states).map(([state, n]) => (
                <Pill key={state} tone={state === "reviewed" ? "emerald" : "amber"}>
                  {n} {state}
                </Pill>
              ))}
            </div>
            {status.data.listening_groups_without_audio > 0 && (
              <Notice tone="warn">
                {status.data.listening_groups_without_audio} listening sets have no audio file and will use your browser's voice. Run <code>setup.bat</code> to render the audio.
              </Notice>
            )}
            <p className="text-xs text-slate-500">
              Exam format: {status.data.profile.name}. Checked against ETS sources on {status.data.profile.verified}.
            </p>
          </div>
        )}
      </Card>

      <p className="text-xs leading-5 text-slate-400">
        {BRAND.name} {boot.data!.app.version}. {BRAND.trademark}
      </p>

      <Modal
        open={resetOpen}
        onClose={() => setResetOpen(false)}
        title="Reset all progress?"
        footer={
          <>
            <Button variant="secondary" onClick={() => setResetOpen(false)}>
              Cancel
            </Button>
            <Button variant="danger" disabled={confirmText !== "RESET"} loading={reset.isPending} onClick={() => reset.mutate()}>
              Delete history
            </Button>
          </>
        }
      >
        <p>This deletes every session, answer, recording and self-mark. Your name, goal and exam date are kept. This can't be undone.</p>
        <label className="mt-4 block text-sm font-medium text-slate-700" htmlFor="confirm-reset">
          Type <strong>RESET</strong> to confirm
        </label>
        <input
          id="confirm-reset"
          value={confirmText}
          onChange={(e) => setConfirmText(e.target.value)}
          className="mt-2 w-full rounded-xl border-0 px-3.5 py-2.5 ring-1 ring-slate-300 focus:ring-2 focus:ring-rose-500 focus:outline-none"
        />
        {reset.isError && <p className="mt-2 text-sm text-rose-600">{(reset.error as Error).message}</p>}
      </Modal>
    </div>
  );
}
