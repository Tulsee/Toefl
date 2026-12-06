import { useQuery } from "@tanstack/react-query";
import { History as HistoryIcon } from "lucide-react";
import { useState } from "react";
import { ButtonLink, Card, cx, EmptyState, FullPageSpinner, PageHeader } from "../components/ui";
import { api } from "../lib/api";
import type { SessionSummary } from "../lib/types";
import { SessionRow } from "./Dashboard";

const FILTERS = [
  { id: "all", label: "All" },
  { id: "practice", label: "Practice" },
  { id: "tests", label: "Tests" },
  { id: "active", label: "In progress" },
] as const;

export function History() {
  const q = useQuery({ queryKey: ["sessions"], queryFn: () => api.get<SessionSummary[]>("/sessions"), staleTime: 0 });
  const [filter, setFilter] = useState<(typeof FILTERS)[number]["id"]>("all");
  if (q.isLoading) return <FullPageSpinner />;
  const all = q.data ?? [];
  const rows = all.filter((s) => {
    const practice = s.kind === "drill" || s.kind === "daily" || s.kind === "practice_mock";
    return filter === "all" || (filter === "practice" && practice) || (filter === "tests" && !practice)
      || (filter === "active" && s.status === "active");
  });

  // Group by day for a calmer list.
  const groups = new Map<string, SessionSummary[]>();
  for (const s of rows) {
    const day = new Date(s.completed_at ?? s.created_at).toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" });
    groups.set(day, [...(groups.get(day) ?? []), s]);
  }

  return (
    <div>
      <PageHeader title="History" subtitle="Every session you've done. Open one to see the answers, explanations and your self-marks." />
      <div className="mb-6 flex flex-wrap gap-1.5">
        {FILTERS.map((f) => (
          <button
            key={f.id}
            onClick={() => setFilter(f.id)}
            className={cx("rounded-full px-3.5 py-1.5 text-sm font-semibold transition", filter === f.id ? "bg-slate-900 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200 hover:ring-slate-300")}
          >
            {f.label}
          </button>
        ))}
      </div>
      {rows.length === 0 ? (
        <EmptyState icon={<HistoryIcon className="size-8" />} title={all.length ? "Nothing here" : "No sessions yet"} action={!all.length && <ButtonLink to="/practice">Start practising</ButtonLink>}>
          {all.length ? "Try another filter." : "Finished practice and tests will appear here."}
        </EmptyState>
      ) : (
        <div className="space-y-6">
          {[...groups.entries()].map(([day, list]) => (
            <section key={day}>
              <h2 className="mb-2 text-xs font-semibold tracking-wider text-slate-500 uppercase">{day}</h2>
              <Card className="divide-y divide-slate-100 px-4 py-1">
                {list.map((s) => (
                  <SessionRow key={s.id} s={s} />
                ))}
              </Card>
            </section>
          ))}
        </div>
      )}
    </div>
  );
}
