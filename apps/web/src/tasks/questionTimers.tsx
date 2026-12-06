import { Clock } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { cx } from "../components/ui";
import { clock } from "../lib/format";
import type { TaskProps } from "./shared";

export interface QuestionTiming {
  interaction: { onFocus: () => void; onPointerDown: () => void };
  timer: ReactNode;
}

export function useQuestionTimers({ group, sessionId, pauseTimers }: TaskProps, ready = true) {
  const key = `question-times:${sessionId}:${group.id}`;
  const [saved] = useState<{ active: string; elapsed: Record<string, number> }>(() => ({
    active: group.items[0].id,
    elapsed: {},
    ...JSON.parse(sessionStorage.getItem(key) ?? "{}"),
  }));
  const [active, setActive] = useState(saved.active);
  const elapsed = useRef(saved.elapsed);
  const [visible, setVisible] = useState(() => !document.hidden);
  const [runningMs, setRunningMs] = useState(0);
  const running = visible && ready && !pauseTimers;

  useEffect(() => {
    const update = () => setVisible(!document.hidden);
    document.addEventListener("visibilitychange", update);
    return () => document.removeEventListener("visibilitychange", update);
  }, []);

  useEffect(() => {
    const start = performance.now();
    const previous = elapsed.current[active] ?? 0;
    setRunningMs(0);
    const persist = () => {
      elapsed.current[active] = previous + (running ? performance.now() - start : 0);
      sessionStorage.setItem(key, JSON.stringify({ active, elapsed: elapsed.current }));
    };
    const interval = running ? window.setInterval(() => setRunningMs(performance.now() - start), 250) : undefined;
    window.addEventListener("pagehide", persist);
    return () => {
      window.removeEventListener("pagehide", persist);
      window.clearInterval(interval);
      persist();
    };
  }, [active, key, running]);

  return (id: string): QuestionTiming => {
    const activate = () => setActive(id);
    return {
      interaction: { onFocus: activate, onPointerDown: activate },
      timer: <QuestionTime ms={(elapsed.current[id] ?? 0) + (id === active && running ? runningMs : 0)} active={id === active && running} />,
    };
  };
}

function QuestionTime({ ms, active }: { ms: number; active: boolean }) {
  const value = clock(Math.floor(ms / 1000) * 1000);
  return (
    <span role="timer" aria-label={`Question time elapsed ${value}`} title="Question time elapsed"
      className={cx("inline-flex shrink-0 items-center gap-1 rounded-md px-1.5 py-0.5 font-mono text-xs leading-4 tabular-nums", active ? "bg-indigo-50 text-indigo-700" : "bg-slate-100 text-slate-600")}>
      <Clock className="size-3" aria-hidden /> {value}
    </span>
  );
}
