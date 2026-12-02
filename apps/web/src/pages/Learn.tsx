import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, BookOpen, Compass, Play } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Markdown } from "../components/Markdown";
import { Button, ButtonLink, Card, ErrorState, FullPageSpinner, PageHeader, SectionBadge, SectionIcon } from "../components/ui";
import { api } from "../lib/api";
import { useStartSession } from "../lib/hooks";
import { SECTION, SECTION_ORDER } from "../lib/sections";
import type { LessonMeta, SectionId, TaskId } from "../lib/types";

export function Learn() {
  const q = useQuery({ queryKey: ["lessons"], queryFn: () => api.get<LessonMeta[]>("/lessons") });
  const [search, setSearch] = useState("");
  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError) return <ErrorState title="Couldn't load lessons" message={q.error.message} />;
  const term = search.trim().toLowerCase();
  const lessons = (q.data ?? []).filter((lesson) =>
    `${lesson.title} ${lesson.summary} ${lesson.section ?? ""}`.toLowerCase().includes(term),
  );
  const handbook = lessons.filter((l) => l.kind === "handbook");
  const guides = lessons.filter((l) => l.kind === "task");

  return (
    <div className="space-y-10">
      <PageHeader title="Learn" subtitle="How the 2026 test works, and a strategy guide for every task. Read the guide, then practise straight away." />
      <div className="flex flex-wrap items-center gap-3">
        <input type="search" aria-label="Search lessons" placeholder="Search lessons" value={search}
          onChange={(event) => setSearch(event.target.value)}
          className="w-full max-w-sm rounded-lg border border-slate-200 px-3 py-2 text-sm" />
        <ButtonLink to="/learn/resources" variant="secondary">Browse resources</ButtonLink>
      </div>
      {!lessons.length && <p className="text-sm text-slate-600">No lessons match this search.</p>}

      {handbook.length > 0 && (
        <section>
          <h2 className="mb-4 flex items-center gap-2 text-lg font-semibold tracking-tight text-slate-900">
            <Compass className="size-5 text-indigo-500" /> Start here
          </h2>
          <div className="grid gap-4 md:grid-cols-3">
            {handbook.map((l, i) => (
              <Link key={l.slug} to={`/learn/${l.slug}`} className="group">
                <Card className="h-full p-5 transition group-hover:-translate-y-0.5 group-hover:shadow-md">
                  <div className="text-xs font-semibold text-indigo-600">Guide {i + 1}</div>
                  <div className="mt-1 font-semibold text-slate-900">{l.title}</div>
                  <p className="mt-1.5 line-clamp-3 text-sm leading-6 text-slate-500">{l.summary}</p>
                  <div className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-slate-900">
                    Read <ArrowRight className="size-4 transition group-hover:translate-x-0.5" />
                  </div>
                </Card>
              </Link>
            ))}
          </div>
        </section>
      )}

      {SECTION_ORDER.map((section) => {
        const items = guides.filter((g) => g.section === section);
        if (!items.length) return null;
        return (
          <section key={section}>
            <div className="mb-4 flex items-center gap-3">
              <SectionIcon section={section} size="sm" />
              <h2 className="text-lg font-semibold tracking-tight text-slate-900">{SECTION[section].name} guides</h2>
            </div>
            <div className="grid gap-3 md:grid-cols-2">
              {items.map((l) => (
                <Link key={l.slug} to={`/learn/${l.slug}`} className="group">
                  <Card className="flex h-full items-start gap-4 p-5 transition group-hover:shadow-md">
                    <BookOpen className={`mt-0.5 size-5 shrink-0 ${SECTION[section].text}`} />
                    <div className="min-w-0">
                      <div className="font-semibold text-slate-900">{l.title}</div>
                      <p className="mt-1 line-clamp-2 text-sm leading-6 text-slate-500">{l.summary}</p>
                    </div>
                  </Card>
                </Link>
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
}

export function Lesson() {
  const { slug = "" } = useParams();
  const q = useQuery({
    queryKey: ["lesson", slug],
    queryFn: () => api.get<{ slug: string; kind: string; title: string; markdown: string; task: TaskId | null }>(`/lessons/${slug}`),
  });
  const list = useQuery({ queryKey: ["lessons"], queryFn: () => api.get<LessonMeta[]>("/lessons") });
  const start = useStartSession();

  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError || !q.data) return <ErrorState title="Guide not found" action={<ButtonLink to="/learn">All guides</ButtonLink>} />;
  const lesson = q.data;
  const meta = list.data?.find((l) => l.slug === slug);
  const section = meta?.section as SectionId | undefined;
  const all = list.data ?? [];
  const pos = all.findIndex((l) => l.slug === slug);
  const next = pos >= 0 ? all[pos + 1] : undefined;

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_280px]">
      <article className="min-w-0">
        <ButtonLink to="/learn" variant="ghost" size="sm" className="-ml-3 mb-4">
          <ArrowLeft className="size-4" /> All guides
        </ButtonLink>
        {section && (
          <div>
            <SectionBadge section={section} />
          </div>
        )}
        <h1 className="mt-3 text-[32px] leading-tight font-bold tracking-tight text-slate-900">{lesson.title}</h1>
        <div className="mt-6">
          <Markdown>{lesson.markdown}</Markdown>
        </div>
        {next && (
          <Link to={`/learn/${next.slug}`} className="group mt-12 block">
            <Card className="flex items-center justify-between p-5 transition group-hover:shadow-md">
              <div>
                <div className="text-xs font-semibold tracking-wider text-slate-500 uppercase">Next guide</div>
                <div className="mt-0.5 font-semibold text-slate-900">{next.title}</div>
              </div>
              <ArrowRight className="size-5 text-slate-400 transition group-hover:translate-x-0.5" />
            </Card>
          </Link>
        )}
      </article>
      <aside className="lg:pt-14">
        <div className="space-y-4 lg:sticky lg:top-10">
          {lesson.task && section ? (
            <Card className="p-5">
              <SectionIcon section={section} />
              <div className="mt-3 font-semibold text-slate-900">Ready to try it?</div>
              <p className="mt-1 text-sm text-slate-500">Practice mode shows the answer and an explanation straight after each set.</p>
              <Button className="mt-4 w-full" loading={start.isPending} onClick={() => start.mutate({ kind: "drill", task: lesson.task!, mode: "guided" })}>
                <Play className="size-4" /> Practise this task
              </Button>
              <Button variant="secondary" className="mt-2 w-full" onClick={() => start.mutate({ kind: "drill", task: lesson.task!, mode: "timed" })}>
                Timed attempt
              </Button>
            </Card>
          ) : (
            <Card className="p-5">
              <div className="font-semibold text-slate-900">Find your starting point</div>
              <p className="mt-1 text-sm text-slate-500">The diagnostic shows which tasks need the most work.</p>
              <ButtonLink to="/tests" className="mt-4 w-full">
                See tests
              </ButtonLink>
            </Card>
          )}
        </div>
      </aside>
    </div>
  );
}
