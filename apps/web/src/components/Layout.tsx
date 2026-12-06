import { BookOpen, ClipboardCheck, History, House, ListRestart, Settings, SpellCheck, Target } from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { BRAND } from "../brand";
import { cefr, daysUntil } from "../lib/format";
import { useBootstrap } from "../lib/hooks";
import { cx, Logo } from "./ui";

const NAV = [
  { to: "/", label: "Home", icon: House, end: true },
  { to: "/practice", label: "Practice", icon: Target },
  { to: "/vocabulary-grammar", label: "Vocabulary & Grammar", icon: SpellCheck },
  { to: "/learn", label: "Learn", icon: BookOpen },
  { to: "/tests", label: "Tests", icon: ClipboardCheck },
  { to: "/mistakes", label: "Mistakes", icon: ListRestart },
  { to: "/history", label: "History", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function Layout() {
  const { data } = useBootstrap();
  const settings = data!.settings;
  const days = daysUntil(settings.exam_date);

  return (
    <div className="min-h-screen lg:pl-64">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-slate-200/80 bg-white lg:flex">
        <div className="px-6 pt-6">
          <Logo />
        </div>
        <nav className="mt-8 flex-1 space-y-1 px-3" aria-label="Main">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                cx(
                  "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-colors",
                  isActive ? "bg-slate-900 text-white shadow-sm" : "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
                )
              }
            >
              <item.icon className="size-[18px]" aria-hidden />
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="mx-4 mb-4 overflow-hidden rounded-2xl bg-linear-to-br from-indigo-600 via-indigo-600 to-violet-600 p-4 text-white shadow-lg shadow-indigo-600/20">
          <div className="text-[11px] font-semibold tracking-wider text-white/70 uppercase">Your goal</div>
          <div className="mt-1 flex items-baseline gap-2">
            <span className="text-3xl font-bold tabular-nums">{settings.goal_overall.toFixed(1)}</span>
            <span className="text-sm text-white/80">overall · {cefr(settings.goal_overall)}</span>
          </div>
          <div className="mt-2 text-[13px] text-white/85">
            {days === null ? (
              <Link to="/settings" className="underline decoration-white/50 underline-offset-2 hover:decoration-white">
                Add your exam date
              </Link>
            ) : days > 0 ? (
              <>Exam in <strong>{days}</strong> {days === 1 ? "day" : "days"}</>
            ) : days === 0 ? (
              "Exam day. Good luck!"
            ) : (
              "Exam date has passed"
            )}
          </div>
        </div>
        <p className="px-6 pb-5 text-[10.5px] leading-snug text-slate-400">{BRAND.trademark}</p>
      </aside>

      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/90 backdrop-blur lg:hidden">
        <div className="flex items-center justify-between px-4 pt-3">
          <Logo />
          <span className="text-xs font-semibold text-slate-500">Goal {settings.goal_overall.toFixed(1)}</span>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 py-2" aria-label="Main">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                cx(
                  "flex shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-[13px] font-medium",
                  isActive ? "bg-slate-900 text-white" : "text-slate-600 hover:bg-slate-100",
                )
              }
            >
              <item.icon className="size-4" aria-hidden />
              {item.label}
            </NavLink>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-6xl px-5 py-8 sm:px-8 lg:px-10 lg:py-10">
        <Outlet />
      </main>
    </div>
  );
}
