import { ArrowLeft, ArrowRight, Check, Layers, Lightbulb, List, RotateCcw, Shuffle, Volume2 } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { Button, Card, cx, EmptyState, ErrorState, FullPageSpinner, Pill, ProgressBar, Segmented } from "../components/ui";
import { canSpeak, speak, useMarkKnown, useVocabulary, wordPattern } from "../lib/study";
import type { StudyLevel, StudyWord } from "../lib/types";

type Status = "all" | "learning" | "known";
type View = "list" | "cards";
type ThemedWord = StudyWord & { theme: string };

const selectClass = "rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm";

export function WordList() {
  const vocabulary = useVocabulary();
  const mark = useMarkKnown();
  const [search, setSearch] = useState("");
  const [theme, setTheme] = useState("");
  const [level, setLevel] = useState<StudyLevel | "">("");
  const [status, setStatus] = useState<Status>("all");
  const [view, setView] = useState<View>("list");

  const known = useMemo(() => new Set(vocabulary.data?.known ?? []), [vocabulary.data?.known]);
  const all = useMemo<ThemedWord[]>(
    () => (vocabulary.data?.themes ?? []).flatMap((t) => t.words.map((w) => ({ ...w, theme: t.id }))),
    [vocabulary.data?.themes],
  );

  if (vocabulary.isLoading) return <FullPageSpinner />;
  if (!vocabulary.data) return <ErrorState title="The word list couldn't load" message={vocabulary.error?.message} />;

  const themes = vocabulary.data.themes;
  const term = search.trim().toLowerCase();
  const matches = (w: ThemedWord) =>
    (!theme || w.theme === theme) &&
    (!level || w.level === level) &&
    (status === "all" || (status === "known") === known.has(w.id)) &&
    (!term || [w.word, w.meaning, ...w.synonyms, ...w.forms].join(" ").toLowerCase().includes(term));
  const shown = all.filter(matches);
  const knownCount = all.filter((w) => known.has(w.id)).length;
  const onMark = (word: string, value: boolean) => mark.mutate({ word, known: value });

  return (
    <div className="space-y-6">
      <Card className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0 flex-1">
          <div className="text-sm font-semibold text-slate-900">
            {knownCount} of {all.length} words marked as known
          </div>
          <ProgressBar value={all.length ? knownCount / all.length : 0} className="mt-2 max-w-md" barClass="bg-emerald-500" label="Words known" />
          <p className="mt-2 text-xs text-slate-500">
            {themes.length} topic lists, from everyday campus words to academic vocabulary. Mark the words you know and the rest stay in your study pile.
          </p>
        </div>
        <Segmented
          label="Word list view"
          value={view}
          onChange={setView}
          options={[
            { value: "list", label: <><List className="size-4" /> List</> },
            { value: "cards", label: <><Layers className="size-4" /> Flashcards</> },
          ]}
        />
      </Card>

      <div className="flex flex-wrap items-center gap-3">
        <input type="search" aria-label="Search words" placeholder="Search words or meanings" value={search}
          onChange={(e) => setSearch(e.target.value)} className="w-full max-w-xs rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm" />
        <select aria-label="Topic list" value={theme} onChange={(e) => setTheme(e.target.value)} className={selectClass}>
          <option value="">All topics</option>
          {themes.map((t) => <option key={t.id} value={t.id}>{t.title}</option>)}
        </select>
        <select aria-label="Level" value={level} onChange={(e) => setLevel(e.target.value as StudyLevel | "")} className={selectClass}>
          <option value="">All levels</option>
          {(["B1", "B2", "C1"] as const).map((l) => <option key={l}>{l}</option>)}
        </select>
        <select aria-label="Show" value={status} onChange={(e) => setStatus(e.target.value as Status)} className={selectClass}>
          <option value="all">All words</option>
          <option value="learning">Still learning</option>
          <option value="known">Known</option>
        </select>
        <span className="text-sm text-slate-500" aria-live="polite">{shown.length} {shown.length === 1 ? "word" : "words"}</span>
      </div>

      {!shown.length ? (
        <EmptyState title="No words match">Try a different search, topic or level.</EmptyState>
      ) : view === "cards" ? (
        <Flashcards key={`${theme}|${level}|${status}|${term}`} words={shown} known={known} onMark={onMark} />
      ) : (
        themes.map((t) => {
          const words = shown.filter((w) => w.theme === t.id);
          if (!words.length) return null;
          return (
            <section key={t.id} aria-labelledby={`theme-${t.id}`}>
              <div className="mb-3">
                <h2 id={`theme-${t.id}`} className="text-lg font-semibold tracking-tight text-slate-900">
                  {t.title} <span className="text-sm font-medium text-slate-400">· {words.length}</span>
                </h2>
                <p className="mt-0.5 max-w-3xl text-sm text-slate-500">{t.description}</p>
              </div>
              <div className="grid gap-4 md:grid-cols-2">
                {words.map((w) => <WordCard key={w.id} word={w} known={known.has(w.id)} onMark={onMark} />)}
              </div>
            </section>
          );
        })
      )}
    </div>
  );
}

function Highlighted({ text, word }: { text: string; word: string }) {
  const match = wordPattern(word).exec(text);
  if (!match) return <>{text}</>;
  return (
    <>
      {text.slice(0, match.index)}
      <mark className="rounded bg-amber-100 px-0.5 font-semibold text-slate-900 not-italic">{match[0]}</mark>
      {text.slice(match.index + match[0].length)}
    </>
  );
}

function SpeakButton({ word }: { word: string }) {
  if (!canSpeak) return null;
  return (
    <button type="button" onClick={(e) => { e.stopPropagation(); speak(word); }} aria-label={`Hear ${word}`}
      className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700">
      <Volume2 className="size-4" />
    </button>
  );
}

function Chips({ label, items }: { label: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div className="flex flex-wrap items-baseline gap-x-2 gap-y-1 text-sm">
      <span className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">{label}</span>
      {items.map((item) => <span key={item} className="rounded-md bg-slate-100 px-1.5 py-0.5 text-[13px] text-slate-700">{item}</span>)}
    </div>
  );
}

function WordDetails({ word }: { word: StudyWord }) {
  return (
    <>
      <p className="text-[15px] leading-6 font-medium text-slate-800">{word.meaning}</p>
      <p className="text-sm leading-6 text-slate-600 italic">“<Highlighted text={word.example} word={word.word} />”</p>
      <div className="space-y-1.5">
        <Chips label="Similar" items={word.synonyms} />
        <Chips label="Opposite" items={word.antonyms} />
        <Chips label="Word family" items={word.forms} />
      </div>
      {word.note && (
        <p className="flex gap-2 rounded-lg bg-amber-50 px-3 py-2 text-[13px] leading-5 text-amber-900">
          <Lightbulb className="mt-0.5 size-4 shrink-0" aria-hidden /> {word.note}
        </p>
      )}
    </>
  );
}

function KnownButton({ word, known, onMark }: { word: string; known: boolean; onMark: (word: string, known: boolean) => void }) {
  return (
    <button type="button" aria-pressed={known} onClick={() => onMark(word, !known)}
      className={cx(
        "inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-[13px] font-semibold transition",
        known ? "bg-emerald-50 text-emerald-700 hover:bg-emerald-100" : "text-slate-500 ring-1 ring-slate-200 hover:bg-slate-50 hover:text-slate-800",
      )}>
      <Check className="size-3.5" aria-hidden /> {known ? "Known" : "Mark as known"}
    </button>
  );
}

function WordCard({ word, known, onMark }: { word: StudyWord; known: boolean; onMark: (word: string, known: boolean) => void }) {
  return (
    <Card className={cx("flex flex-col gap-3 p-5", known && "bg-emerald-50/30")}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex flex-wrap items-baseline gap-x-2">
          <h3 className="text-lg font-semibold text-slate-900">{word.word}</h3>
          <span className="text-sm text-slate-500 italic">{word.pos}</span>
        </div>
        <div className="flex items-center gap-1">
          <Pill>{word.level}</Pill>
          <SpeakButton word={word.word} />
        </div>
      </div>
      <WordDetails word={word} />
      <div className="mt-auto pt-1">
        <KnownButton word={word.id} known={known} onMark={onMark} />
      </div>
    </Card>
  );
}

function shuffled<T>(items: T[]): T[] {
  const out = [...items];
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

/** One card at a time: the word on the front, the meaning on the back. The deck is fixed when it opens,
 *  so marking a card doesn't reshuffle the cards still to come. */
function Flashcards({ words, known, onMark }: { words: StudyWord[]; known: Set<string>; onMark: (word: string, known: boolean) => void }) {
  const [deck, setDeck] = useState(words);
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const [answers, setAnswers] = useState<Record<string, boolean>>({});
  const done = index >= deck.length;
  const card = deck[Math.min(index, deck.length - 1)];

  const go = useCallback((to: number) => {
    setIndex(Math.max(0, Math.min(to, deck.length)));
    setFlipped(false);
  }, [deck.length]);
  const answer = useCallback((value: boolean) => {
    onMark(card.id, value);
    setAnswers((a) => ({ ...a, [card.id]: value }));
    go(index + 1);
  }, [card.id, go, index, onMark]);
  const restart = (cards: StudyWord[]) => {
    setDeck(cards);
    setAnswers({});
    setIndex(0);
    setFlipped(false);
  };

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement;
      if (done || e.altKey || e.ctrlKey || e.metaKey || target.closest("input, select, textarea")) return;
      if (e.key === "ArrowRight") go(index + 1);
      else if (e.key === "ArrowLeft") go(index - 1);
      else if ((e.key === " " || e.key === "Enter") && !target.closest("button")) {
        e.preventDefault();
        setFlipped((f) => !f);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [done, go, index]);

  if (done) {
    const learning = deck.filter((w) => answers[w.id] === false);
    const knew = deck.filter((w) => answers[w.id] === true).length;
    return (
      <Card className="mx-auto max-w-xl p-8 text-center">
        <div className="text-lg font-semibold text-slate-900">You've been through all {deck.length} cards</div>
        <p className="mt-1 text-sm text-slate-500">
          {knew} marked as known · {learning.length} still learning · {deck.length - knew - learning.length} skipped
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          <Button onClick={() => restart(deck)}><RotateCcw className="size-4" /> Go through again</Button>
          {learning.length > 0 && <Button variant="secondary" onClick={() => restart(learning)}>Review the {learning.length} I'm still learning</Button>}
        </div>
      </Card>
    );
  }

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-3 flex items-center justify-between gap-3">
        <span className="text-sm font-medium text-slate-500" aria-live="polite">Card {index + 1} of {deck.length}</span>
        <Button variant="ghost" size="sm" onClick={() => restart(shuffled(deck))}><Shuffle className="size-4" /> Shuffle</Button>
      </div>
      <ProgressBar value={index / deck.length} className="mb-4" label="Cards completed" />

      <Card className="relative min-h-[320px] p-0">
        <div className="absolute top-3 right-3 z-10 flex items-center gap-1">
          {known.has(card.id) && <Pill tone="emerald"><Check className="size-3" /> Known</Pill>}
          <SpeakButton word={card.word} />
        </div>
        <button type="button" onClick={() => setFlipped((f) => !f)} aria-label={flipped ? `Hide the meaning of ${card.word}` : `Show the meaning of ${card.word}`}
          className="flex min-h-[320px] w-full flex-col items-center justify-center rounded-2xl p-8 text-center">
          {!flipped ? (
            <div key="front" className="animate-fade-in">
              <div className="text-[34px] leading-tight font-bold tracking-tight text-slate-900">{card.word}</div>
              <div className="mt-2 text-slate-500 italic">{card.pos} · {card.level}</div>
              <div className="mt-8 text-sm text-slate-400">Say what it means, then click or press Space to check</div>
            </div>
          ) : (
            <div key="back" className="w-full animate-fade-in space-y-3 text-left">
              <div className="text-xl font-bold text-slate-900">{card.word} <span className="text-sm font-normal text-slate-500 italic">{card.pos}</span></div>
              <WordDetails word={card} />
            </div>
          )}
        </button>
      </Card>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <Button variant="ghost" size="sm" onClick={() => go(index - 1)} disabled={index === 0} aria-label="Previous card">
          <ArrowLeft className="size-4" /> Back
        </Button>
        <div className="flex gap-2">
          <Button variant="secondary" onClick={() => answer(false)}>Still learning</Button>
          <Button variant="success" onClick={() => answer(true)}><Check className="size-4" /> I know this</Button>
        </div>
        <Button variant="ghost" size="sm" onClick={() => go(index + 1)} aria-label="Skip card">
          Skip <ArrowRight className="size-4" />
        </Button>
      </div>
      <p className="mt-3 text-center text-xs text-slate-400">Keys: Space to flip, ← and → to move.</p>
    </div>
  );
}
