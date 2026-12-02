import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ButtonLink, Card, ErrorState, FullPageSpinner, PageHeader, Pill } from "../components/ui";
import { api } from "../lib/api";

type Resource = {
  id: string;
  title: string;
  category: string;
  summary: string;
  guidance: string;
  links: { title: string; url: string }[];
};

export function Resources() {
  const query = useQuery({
    queryKey: ["resources"],
    queryFn: () => api.get<{ reviewed: string | null; entries: Resource[] }>("/resources"),
  });
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  if (query.isLoading) return <FullPageSpinner />;
  if (query.isError) return <ErrorState title="Couldn't load the catalog" message={query.error.message} />;

  const entries = query.data?.entries ?? [];
  const categories = [...new Set(entries.map((entry) => entry.category))];
  const term = search.trim().toLowerCase();
  const results = entries.filter((entry) => (!category || entry.category === category)
    && `${entry.title} ${entry.summary} ${entry.guidance}`.toLowerCase().includes(term));

  return (
    <div className="space-y-5">
      <PageHeader title="Resource catalog" subtitle="Browse offline summaries of exam references, practice providers, and open English materials." />
      <div className="flex flex-wrap items-center gap-3">
        <input type="search" aria-label="Search resources" value={search} placeholder="Search resources"
          onChange={(event) => setSearch(event.target.value)} className="rounded-lg border border-slate-200 px-3 py-2 text-sm" />
        <select aria-label="Resource category" value={category} onChange={(event) => setCategory(event.target.value)}
          className="rounded-lg border border-slate-200 px-3 py-2 text-sm">
          <option value="">All categories</option>
          {categories.map((value) => <option key={value}>{value}</option>)}
        </select>
        <ButtonLink to="/learn" variant="ghost">Back to lessons</ButtonLink>
      </div>
      {!results.length && <p className="text-sm text-slate-600">No resources match this search.</p>}
      <div className="grid gap-4 md:grid-cols-2">
        {results.map((entry) => (
          <Card key={entry.id} className="space-y-2 p-5">
            <Pill>{entry.category}</Pill>
            <h2 className="font-semibold text-slate-900">{entry.title}</h2>
            <p className="text-sm text-slate-700">{entry.summary}</p>
            <p className="text-sm text-slate-600">{entry.guidance}</p>
            <div className="flex flex-wrap gap-x-4 gap-y-1">
              {entry.links.map((link) => (
                <a key={link.url} href={link.url} target="_blank" rel="noreferrer"
                  className="text-sm font-semibold text-indigo-700 underline">{link.title}</a>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
