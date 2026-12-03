import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Calculator, Clock, Lock, Route } from "lucide-react";
import { useState } from "react";
import { Button, ButtonLink, Card, cx, ErrorState, FullPageSpinner, PageHeader, Pill } from "../components/ui";
import { api } from "../lib/api";
import { useStartSession } from "../lib/hooks";
import { SECTION, SECTION_ORDER } from "../lib/sections";
import type { SectionId, TestForm } from "../lib/types";

export function Tests() {
  const q = useQuery({ queryKey: ["tests", "practice"], queryFn: () => api.get<TestForm[]>("/tests?include_practice=true") });
  const start = useStartSession();
  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError) return <ErrorState title="Couldn't load tests" message={q.error.message} />;
  const forms = q.data ?? [];

  return (
    <div className="space-y-10">
      <PageHeader title="Tests" subtitle="Timed, exam-style tests in the real section order. Answers and explanations unlock when you finish." />

      <section className="space-y-4">
        {forms.map((f) => (
          <Card key={f.id} className="overflow-hidden">
            <div className="flex flex-col gap-6 p-6 lg:flex-row lg:items-start">
              <div className="flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Pill tone="indigo">{f.kind === "diagnostic" ? "Diagnostic" : f.practice_only ? "Full practice mock" : "Reviewed benchmark"}</Pill>
                  {!f.reviewed && <Pill tone="amber">Draft questions</Pill>}
                  {f.adaptive && (
                    <Pill>
                      <Route className="size-3" /> Adaptive
                    </Pill>
                  )}
                  {f.estimated_minutes && (
                    <Pill>
                      <Clock className="size-3" /> About {f.estimated_minutes} min
                    </Pill>
                  )}
                  {f.completed > 0 && <Pill tone="emerald">Completed {f.completed}×</Pill>}
                </div>
                <h2 className="mt-3 text-xl font-semibold tracking-tight text-slate-900">{f.title}</h2>
                <p className="mt-1.5 max-w-2xl text-[15px] leading-7 text-slate-600">{f.description}</p>
                {f.practice_only && (
                  <p className="mt-2 text-sm text-amber-800">
                    {f.reviewed
                      ? "You opened this form in practice. It stays available for practice."
                      : "These questions are awaiting independent review. If you start this form, save a different form for a future benchmark."}
                  </p>
                )}
                <div className="mt-5 flex flex-wrap items-center gap-2">
                  {f.active_session_id ? (
                    <ButtonLink to={`/session/${f.active_session_id}`} variant="brand">
                      Resume <ArrowRight className="size-4" />
                    </ButtonLink>
                  ) : (
                    <Button loading={start.isPending} onClick={() => start.mutate({ kind: f.practice_only ? "practice_form" : "form", form_id: f.id })}>
                      {f.practice_only ? "Start as practice" : f.completed ? "Take it again" : "Start test"} <ArrowRight className="size-4" />
                    </Button>
                  )}
                  {f.last_session_id && (
                    <ButtonLink to={`/review/${f.last_session_id}`} variant="secondary">
                      See last result
                    </ButtonLink>
                  )}
                </div>
                {f.completed > 0 && f.kind === "diagnostic" && (
                  <p className="mt-3 text-xs text-slate-500">Retaking the same diagnostic shows familiar questions, so the result will be less informative.</p>
                )}
              </div>
              <ol className="w-full shrink-0 space-y-1.5 rounded-2xl bg-slate-50 p-4 lg:w-80">
                {f.parts.map((p, i) => (
                  <li key={i} className="flex items-center gap-2.5 text-sm text-slate-700">
                    <span className={cx("size-2 shrink-0 rounded-full", SECTION[p.section].bar)} />
                    <span className="flex-1">{p.label}</span>
                    {p.module === "stage2" && <Route className="size-3.5 text-slate-400" aria-label="Adaptive module" />}
                  </li>
                ))}
              </ol>
            </div>
          </Card>
        ))}

        {!forms.some((form) => form.kind === "mock") && <Card className="flex flex-col items-start gap-4 border-dashed p-6 sm:flex-row sm:items-center">
          <span className="grid size-10 place-items-center rounded-xl bg-slate-100 text-slate-400">
            <Lock className="size-5" />
          </span>
          <div className="flex-1">
            <div className="font-semibold text-slate-900">Full mock tests</div>
            <p className="text-sm text-slate-500">There are no complete mock packs available. You can take a timed section test from Practice.</p>
          </div>
          <ButtonLink to="/practice" variant="secondary">
            Section tests
          </ButtonLink>
        </Card>}
        {start.isError && <p className="text-sm text-rose-600">{(start.error as Error).message}</p>}
      </section>

      <ScoreCalculator />
    </div>
  );
}

const BANDS = [1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5, 5.5, 6];

function ScoreCalculator() {
  const [bands, setBands] = useState<Record<SectionId, number>>({ reading: 4.5, listening: 4.5, writing: 4, speaking: 4 });
  const [takenOn, setTakenOn] = useState("");
  const queryClient = useQueryClient();
  const reports = useQuery({
    queryKey: ["official-scores"],
    queryFn: () => api.get<(Record<SectionId, number> & { taken_on: string; overall: number })[]>("/scores/official"),
  });
  const save = useMutation({
    mutationFn: () => api.post("/scores/official", { ...bands, taken_on: takenOn }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["official-scores"] }),
  });
  const calc = useMutation({ mutationFn: (b: Record<SectionId, number>) => api.post<{ overall: number; cefr: string }>("/scores/overall", b) });
  const mean = (bands.reading + bands.listening + bands.writing + bands.speaking) / 4;

  return (
    <section>
      <Card className="overflow-hidden">
        <div className="grid lg:grid-cols-[minmax(0,1fr)_320px]">
          <div className="p-6">
            <div className="flex items-center gap-2">
              <Calculator className="size-5 text-slate-400" />
              <h2 className="text-lg font-semibold tracking-tight text-slate-900">Overall score calculator</h2>
            </div>
            <p className="mt-1 text-sm text-slate-500">Enter the section bands from your official score report to see how the overall band is worked out.</p>
            <div className="mt-6 grid gap-5 sm:grid-cols-2">
              {SECTION_ORDER.map((s) => (
                <div key={s}>
                  <label className="text-sm font-semibold text-slate-700" htmlFor={`band-${s}`}>
                    {SECTION[s].name}
                  </label>
                  <div className="mt-2 flex items-center gap-3">
                    <input
                      id={`band-${s}`}
                      type="range"
                      min={0}
                      max={BANDS.length - 1}
                      value={BANDS.indexOf(bands[s])}
                      onChange={(e) => {
                        setBands((b) => ({ ...b, [s]: BANDS[Number(e.target.value)] }));
                        calc.reset();
                      }}
                      className="flex-1 accent-slate-900"
                    />
                    <span className={cx("w-12 rounded-lg py-1 text-center text-sm font-bold tabular-nums", SECTION[s].soft, SECTION[s].text)}>{bands[s].toFixed(1)}</span>
                  </div>
                </div>
              ))}
            </div>
            <Button className="mt-6" onClick={() => calc.mutate(bands)} loading={calc.isPending}>
              Calculate overall
            </Button>
          </div>
          <div className="flex flex-col justify-center bg-slate-900 p-6 text-white">
            {calc.data ? (
              <div className="animate-fade-in">
                <div className="text-sm text-slate-400">Overall band</div>
                <div className="mt-1 flex items-baseline gap-3">
                  <span className="text-5xl font-bold tabular-nums">{calc.data.overall.toFixed(1)}</span>
                  <span className="rounded-lg bg-white/10 px-2 py-0.5 text-sm font-semibold">CEFR {calc.data.cefr}</span>
                </div>
                <p className="mt-4 text-sm leading-6 text-slate-300">
                  The average of your four bands is {mean.toFixed(3).replace(/0+$/, "").replace(/\.$/, "")}. ETS rounds the average to the nearest half band, rounding .25 and .75 up.
                </p>
              </div>
            ) : (
              <p className="text-sm leading-6 text-slate-300">Your overall band is the average of the four section bands, rounded to the nearest 0.5.</p>
            )}
            <p className="mt-4 text-xs text-slate-500">For official results only. Bandwise does not turn practice results into band scores.</p>
          </div>
        </div>
      </Card>
      <Card className="mt-4 space-y-3 p-5">
        <h2 className="text-lg font-semibold text-slate-900">Official score history</h2>
        <p className="text-sm text-slate-600">After entering your official section bands above, save them with the test date.</p>
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm font-medium text-slate-700">
            Test date
            <input type="date" min="2026-01-21" value={takenOn} onChange={(event) => setTakenOn(event.target.value)}
              className="mt-1 block rounded-lg border border-slate-200 px-3 py-2" />
          </label>
          <Button variant="secondary" disabled={!takenOn} loading={save.isPending} onClick={() => save.mutate()}>
            Save official result
          </Button>
        </div>
        {save.isError && <p role="alert" className="text-sm text-rose-700">{save.error.message}</p>}
        {reports.isError && <p role="alert" className="text-sm text-rose-700">{reports.error.message}</p>}
        {(reports.data ?? []).map((report) => (
          <div key={report.taken_on} className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-sm">
            <p><strong>{report.taken_on}</strong> · Overall {report.overall.toFixed(1)}</p>
            <p className="text-slate-600">{SECTION_ORDER.map((section) => `${SECTION[section].name} ${report[section].toFixed(1)}`).join(" · ")}</p>
          </div>
        ))}
      </Card>
    </section>
  );
}
