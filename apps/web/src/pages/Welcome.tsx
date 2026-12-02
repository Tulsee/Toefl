import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, BookOpen, ClipboardCheck, Headphones, Mic, PenLine, Target } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { MicCheck } from "../components/MicCheck";
import { Button, cx, Logo } from "../components/ui";
import { BRAND } from "../brand";
import { api } from "../lib/api";
import { GoalPicker } from "./Settings";

export function Welcome() {
  const [step, setStep] = useState(0);
  const [name, setName] = useState("");
  const [goal, setGoal] = useState(5);
  const [examDate, setExamDate] = useState("");
  const qc = useQueryClient();
  const navigate = useNavigate();

  const finish = useMutation({
    mutationFn: async (next: "diagnostic" | "home") => {
      await api.put("/settings", { name, goal_overall: goal, exam_date: examDate || null, onboarded: true });
      if (next === "diagnostic") {
        const { id } = await api.post<{ id: string }>("/sessions", { kind: "form", form_id: "diagnostic-a" });
        return `/session/${id}`;
      }
      return "/";
    },
    onSuccess: async (to) => {
      await qc.invalidateQueries({ queryKey: ["bootstrap"] });
      navigate(to, { replace: true });
    },
  });

  const steps = ["Welcome", "Your goal", "Sound check", "Start"];

  return (
    <div className="min-h-screen bg-linear-to-br from-slate-50 via-white to-indigo-50/60">
      <div className="mx-auto flex min-h-screen max-w-2xl flex-col px-5 py-8">
        <div className="flex items-center justify-between">
          <Logo />
          <div className="flex gap-1.5" aria-label={`Step ${step + 1} of ${steps.length}`}>
            {steps.map((_, i) => (
              <span key={i} className={cx("h-1.5 rounded-full transition-all", i === step ? "w-8 bg-slate-900" : i < step ? "w-4 bg-slate-400" : "w-4 bg-slate-200")} />
            ))}
          </div>
        </div>

        <div key={step} className="flex flex-1 animate-fade-in flex-col justify-center py-12">
          {step === 0 && (
            <div>
              <h1 className="text-4xl leading-tight font-bold tracking-tight text-slate-900 sm:text-5xl">
                Prepare for the new TOEFL iBT, <span className="bg-linear-to-r from-indigo-600 to-violet-600 bg-clip-text text-transparent">one skill at a time.</span>
              </h1>
              <p className="mt-5 text-lg leading-8 text-slate-600">{BRAND.tagline}</p>
              <div className="mt-8 grid gap-3 sm:grid-cols-2">
                {[
                  { icon: BookOpen, title: "All 12 task types", text: "Built for the format introduced in January 2026." },
                  { icon: Headphones, title: "Real audio, offline", text: "Listening and speaking work without the internet." },
                  { icon: ClipboardCheck, title: "Every answer explained", text: "See the evidence for every right and wrong answer." },
                  { icon: Target, title: "A plan that adapts", text: "Your next practice targets your weakest tasks." },
                ].map((f) => (
                  <div key={f.title} className="flex gap-3 rounded-2xl bg-white/80 p-4 ring-1 ring-slate-200">
                    <f.icon className="mt-0.5 size-5 shrink-0 text-indigo-600" />
                    <div>
                      <div className="text-sm font-semibold text-slate-900">{f.title}</div>
                      <div className="text-[13px] text-slate-500">{f.text}</div>
                    </div>
                  </div>
                ))}
              </div>
              <div className="mt-8">
                <label htmlFor="welcome-name" className="text-sm font-semibold text-slate-700">
                  What should we call you? <span className="font-normal text-slate-400">(optional)</span>
                </label>
                <input
                  id="welcome-name"
                  value={name}
                  maxLength={60}
                  autoFocus
                  onChange={(e) => setName(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && setStep(1)}
                  placeholder="Your first name"
                  className="mt-2 block w-full max-w-sm rounded-xl border-0 bg-white px-4 py-3 text-[15px] shadow-sm ring-1 ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                />
              </div>
            </div>
          )}

          {step === 1 && (
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-slate-900">What score do you need{name ? `, ${name}` : ""}?</h1>
              <p className="mt-3 text-slate-600">TOEFL iBT reports an overall band from 1 to 6 in half-band steps. Check what your university or programme asks for.</p>
              <div className="mt-6">
                <GoalPicker value={goal} onChange={setGoal} />
              </div>
              <div className="mt-8">
                <label htmlFor="welcome-date" className="text-sm font-semibold text-slate-700">
                  When is your exam? <span className="font-normal text-slate-400">(optional)</span>
                </label>
                <input
                  id="welcome-date"
                  type="date"
                  value={examDate}
                  onChange={(e) => setExamDate(e.target.value)}
                  className="mt-2 block rounded-xl border-0 bg-white px-4 py-3 text-[15px] shadow-sm ring-1 ring-slate-300 focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                />
              </div>
            </div>
          )}

          {step === 2 && (
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-slate-900">Quick sound check</h1>
              <p className="mt-3 mb-6 text-slate-600">Listening and speaking need speakers and a microphone. You can skip this and test later in Settings.</p>
              <MicCheck />
            </div>
          )}

          {step === 3 && (
            <div>
              <h1 className="text-3xl font-bold tracking-tight text-slate-900">How would you like to start?</h1>
              <p className="mt-3 text-slate-600">We recommend the diagnostic: it shows where you are on every task, so your practice goes where it counts.</p>
              <div className="mt-8 grid gap-4 sm:grid-cols-2">
                <button
                  onClick={() => finish.mutate("diagnostic")}
                  disabled={finish.isPending}
                  className="group rounded-2xl bg-slate-900 p-6 text-left text-white shadow-lg transition hover:-translate-y-0.5 hover:shadow-xl disabled:opacity-60"
                >
                  <ClipboardCheck className="size-6 text-indigo-300" />
                  <div className="mt-4 text-lg font-semibold">Take the diagnostic</div>
                  <div className="mt-1 text-sm text-slate-300">About 35 minutes · all four skills · adaptive</div>
                  <div className="mt-4 inline-flex items-center gap-1 text-sm font-semibold">
                    Recommended <ArrowRight className="size-4 transition group-hover:translate-x-0.5" />
                  </div>
                </button>
                <button
                  onClick={() => finish.mutate("home")}
                  disabled={finish.isPending}
                  className="group rounded-2xl bg-white p-6 text-left shadow-sm ring-1 ring-slate-200 transition hover:-translate-y-0.5 hover:shadow-md disabled:opacity-60"
                >
                  <div className="flex gap-1.5 text-slate-400">
                    <BookOpen className="size-5" />
                    <Headphones className="size-5" />
                    <PenLine className="size-5" />
                    <Mic className="size-5" />
                  </div>
                  <div className="mt-4 text-lg font-semibold text-slate-900">Explore first</div>
                  <div className="mt-1 text-sm text-slate-500">Look around and try short practice sets.</div>
                  <div className="mt-4 inline-flex items-center gap-1 text-sm font-semibold text-slate-900">
                    Go to home <ArrowRight className="size-4 transition group-hover:translate-x-0.5" />
                  </div>
                </button>
              </div>
              {finish.isError && <p className="mt-4 text-sm text-rose-600">{(finish.error as Error).message}</p>}
            </div>
          )}
        </div>

        <div className="flex items-center justify-between">
          {step > 0 ? (
            <Button variant="ghost" onClick={() => setStep((s) => s - 1)}>
              <ArrowLeft className="size-4" /> Back
            </Button>
          ) : (
            <span />
          )}
          {step < 3 && (
            <Button size="lg" onClick={() => setStep((s) => s + 1)}>
              {step === 2 ? "Continue" : "Next"} <ArrowRight className="size-4" />
            </Button>
          )}
        </div>
        <p className="mt-8 text-center text-[11px] text-slate-400">{BRAND.trademark}</p>
      </div>
    </div>
  );
}
