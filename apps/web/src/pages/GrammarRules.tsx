import { ArrowLeft, ArrowRight, Check, CircleCheck, CircleX, Dumbbell, Lightbulb, Play } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Button, ButtonLink, Card, cx, EmptyState, ErrorState, FullPageSpinner, Notice, Pill } from "../components/ui";
import { useStartSession } from "../lib/hooks";
import { TASK_NAMES } from "../lib/sections";
import { SKILL_LABEL, useGrammar } from "../lib/study";
import type { GrammarCategory, GrammarTopic, StudyLevel } from "../lib/types";

function topicText(topic: GrammarTopic) {
  return [
    topic.title, topic.summary, topic.remember,
    ...topic.rules.flatMap((r) => [r.rule, r.pattern ?? "", ...r.examples]),
    ...topic.confusions.flatMap((c) => [c.wrong, c.right, c.why]),
  ].join(" ").toLowerCase();
}

export function GrammarRules() {
  const grammar = useGrammar();
  const [search, setSearch] = useState("");
  const [level, setLevel] = useState<StudyLevel | "">("");
  if (grammar.isLoading) return <FullPageSpinner />;
  if (!grammar.data) return <ErrorState title="The grammar rules couldn't load" message={grammar.error?.message} />;

  const term = search.trim().toLowerCase();
  const categories = grammar.data.categories
    .map((c) => ({ ...c, topics: c.topics.filter((t) => (!level || t.level === level) && (!term || topicText(t).includes(term))) }))
    .filter((c) => c.topics.length);
  const total = grammar.data.categories.reduce((n, c) => n + c.topics.length, 0);

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center gap-3">
        <input type="search" aria-label="Search grammar rules" placeholder="Search rules, e.g. since, despite, its" value={search}
          onChange={(e) => setSearch(e.target.value)} className="w-full max-w-xs rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm" />
        <select aria-label="Level" value={level} onChange={(e) => setLevel(e.target.value as StudyLevel | "")}
          className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm">
          <option value="">All levels</option>
          {(["B1", "B2", "C1"] as const).map((l) => <option key={l}>{l}</option>)}
        </select>
        <span className="text-sm text-slate-500" aria-live="polite">
          {categories.reduce((n, c) => n + c.topics.length, 0)} of {total} topics
        </span>
      </div>

      {!categories.length && <EmptyState title="No rules match">Try another word, such as a preposition or a tense name.</EmptyState>}

      {categories.map((category) => (
        <section key={category.id} aria-labelledby={`cat-${category.id}`}>
          <h2 id={`cat-${category.id}`} className="text-lg font-semibold tracking-tight text-slate-900">{category.title}</h2>
          <p className="mt-0.5 mb-4 max-w-3xl text-sm text-slate-500">{category.description}</p>
          <div className="grid gap-3 md:grid-cols-2">
            {category.topics.map((topic) => (
              <Link key={topic.id} to={`/vocabulary-grammar/grammar/${topic.id}`} className="group">
                <Card className="flex h-full flex-col p-5 transition group-hover:-translate-y-0.5 group-hover:shadow-md">
                  <div className="flex items-start justify-between gap-3">
                    <div className="font-semibold text-slate-900">{topic.title}</div>
                    <Pill>{topic.level}</Pill>
                  </div>
                  <p className="mt-1.5 line-clamp-2 flex-1 text-sm leading-6 text-slate-500">{topic.summary}</p>
                  <div className="mt-3 flex items-center justify-between text-[13px]">
                    <span className="text-slate-500">
                      {topic.rules.length} rules · <span className="text-rose-600">{topic.confusions.length} common mistakes</span>
                    </span>
                    <ArrowRight className="size-4 text-slate-400 transition group-hover:translate-x-0.5" aria-hidden />
                  </div>
                </Card>
              </Link>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}

export function GrammarTopicPage() {
  const { topicId = "" } = useParams();
  const grammar = useGrammar();
  const start = useStartSession();
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [topicId]);
  if (grammar.isLoading) return <FullPageSpinner />;
  const categories = grammar.data?.categories ?? [];
  const category = categories.find((c) => c.topics.some((t) => t.id === topicId));
  const topic = category?.topics.find((t) => t.id === topicId);
  if (!category || !topic)
    return <ErrorState title="Grammar topic not found" message={grammar.error?.message}
      action={<ButtonLink to="/vocabulary-grammar/grammar">All grammar rules</ButtonLink>} />;

  const ordered = categories.flatMap((c) => c.topics);
  const position = ordered.findIndex((t) => t.id === topic.id);
  const previous = ordered[position - 1];
  const next = ordered[position + 1];
  const practice = topic.practice;

  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_280px]">
      <article className="min-w-0">
        <ButtonLink to="/vocabulary-grammar/grammar" variant="ghost" size="sm" className="-ml-3 mb-3">
          <ArrowLeft className="size-4" /> All grammar rules
        </ButtonLink>
        <div className="text-xs font-semibold tracking-wider text-indigo-600 uppercase">{category.title}</div>
        <h2 className="mt-1 text-[28px] leading-tight font-bold tracking-tight text-slate-900">{topic.title}</h2>
        <p className="mt-2 max-w-2xl text-[15px] leading-7 text-slate-600">{topic.summary}</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Pill>{topic.level}</Pill>
          <Pill tone="indigo">{topic.rules.length} rules</Pill>
          <Pill tone="rose">{topic.confusions.length} common mistakes</Pill>
        </div>

        <section aria-labelledby="rules" className="mt-8">
          <h3 id="rules" className="mb-4 text-lg font-semibold text-slate-900">The rules</h3>
          <ol className="space-y-3">
            {topic.rules.map((rule, i) => (
              <li key={i}>
                <Card className="flex gap-4 p-5">
                  <span className="grid size-7 shrink-0 place-items-center rounded-full bg-indigo-50 text-sm font-bold text-indigo-700">{i + 1}</span>
                  <div className="min-w-0 space-y-2.5">
                    <p className="text-[15px] leading-7 text-slate-800">{rule.rule}</p>
                    {rule.pattern && (
                      <p className="inline-block rounded-lg bg-slate-900 px-3 py-1.5 font-mono text-[13px] text-white">{rule.pattern}</p>
                    )}
                    <ul className="space-y-1.5">
                      {rule.examples.map((example) => (
                        <li key={example} className="flex gap-2 text-sm leading-6 text-slate-600">
                          <Check className="mt-1 size-4 shrink-0 text-emerald-500" aria-hidden />
                          <span>{example}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </Card>
              </li>
            ))}
          </ol>
        </section>

        <section aria-labelledby="confusions" className="mt-10">
          <h3 id="confusions" className="text-lg font-semibold text-slate-900">Where learners get confused</h3>
          <p className="mt-1 mb-4 text-sm text-slate-500">Each mistake below is common in speaking and writing. Read the wrong sentence, try to fix it, then check.</p>
          <div className="space-y-3">
            {topic.confusions.map((c) => (
              <Card key={c.wrong} className="overflow-hidden p-0">
                <div className="grid sm:grid-cols-2">
                  <div className="flex gap-2.5 border-b border-rose-100 bg-rose-50/60 px-5 py-3.5 sm:border-r sm:border-b-0">
                    <CircleX className="mt-0.5 size-[18px] shrink-0 text-rose-500" aria-label="Wrong" />
                    <span className="text-[15px] leading-6 text-rose-900 line-through decoration-rose-300">{c.wrong}</span>
                  </div>
                  <div className="flex gap-2.5 bg-emerald-50/60 px-5 py-3.5">
                    <CircleCheck className="mt-0.5 size-[18px] shrink-0 text-emerald-600" aria-label="Right" />
                    <span className="text-[15px] leading-6 font-medium text-emerald-900">{c.right}</span>
                  </div>
                </div>
                <p className="border-t border-slate-100 px-5 py-3 text-sm leading-6 text-slate-600">
                  <span className="font-semibold text-slate-800">Why: </span>{c.why}
                </p>
              </Card>
            ))}
          </div>
        </section>

        <Notice tone="info" className="mt-8 flex gap-3 text-[15px]">
          <Lightbulb className="mt-0.5 size-5 shrink-0" aria-hidden />
          <span><span className="font-semibold">Remember: </span>{topic.remember}</span>
        </Notice>

        <div className="mt-10 grid gap-3 sm:grid-cols-2">
          {previous ? <TopicLink topic={previous} label="Previous topic" /> : <span />}
          {next && <TopicLink topic={next} label="Next topic" alignRight />}
        </div>
      </article>

      <aside className="lg:pt-12">
        <div className="space-y-4 lg:sticky lg:top-10">
          <Card className="p-5">
            <Dumbbell className="size-5 text-indigo-500" aria-hidden />
            {practice ? (
              <>
                <div className="mt-3 font-semibold text-slate-900">Practise this rule</div>
                <p className="mt-1 text-sm text-slate-500">
                  {TASK_NAMES[practice.task]}{practice.skill ? ` · ${SKILL_LABEL[practice.skill] ?? practice.skill}` : ""}. Practice mode explains each answer.
                </p>
                {start.isError && <Notice tone="error" className="mt-3">{start.error.message}</Notice>}
                <Button className="mt-4 w-full" loading={start.isPending}
                  onClick={() => start.mutate({ kind: "drill", task: practice.task, skill: practice.skill, mode: "guided" })}>
                  <Play className="size-4" /> Start practice
                </Button>
              </>
            ) : (
              <>
                <div className="mt-3 font-semibold text-slate-900">Use it in your answers</div>
                <p className="mt-1 text-sm text-slate-500">This rule matters most in Write an Email, Academic Discussion and Take an Interview. Check it when you mark your own answers.</p>
                <ButtonLink to="/vocabulary-grammar/practice" variant="secondary" className="mt-4 w-full">Practice drills</ButtonLink>
              </>
            )}
          </Card>
          <CategoryToc category={category} current={topic.id} />
        </div>
      </aside>
    </div>
  );
}

function TopicLink({ topic, label, alignRight }: { topic: GrammarTopic; label: string; alignRight?: boolean }) {
  return (
    <Link to={`/vocabulary-grammar/grammar/${topic.id}`} className="group">
      <Card className={cx("h-full p-4 transition group-hover:shadow-md", alignRight && "text-right")}>
        <div className="text-xs font-semibold tracking-wider text-slate-500 uppercase">{label}</div>
        <div className="mt-0.5 font-semibold text-slate-900">{topic.title}</div>
      </Card>
    </Link>
  );
}

function CategoryToc({ category, current }: { category: GrammarCategory; current: string }) {
  return (
    <Card className="p-5">
      <div className="text-xs font-semibold tracking-wider text-slate-500 uppercase">{category.title}</div>
      <ul className="mt-2 space-y-0.5">
        {category.topics.map((t) => (
          <li key={t.id}>
            <Link to={`/vocabulary-grammar/grammar/${t.id}`} aria-current={t.id === current ? "page" : undefined}
              className={cx("block rounded-lg px-2 py-1.5 text-sm",
                t.id === current ? "bg-slate-100 font-semibold text-slate-900" : "text-slate-600 hover:bg-slate-50 hover:text-slate-900")}>
              {t.title}
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  );
}
