import { CircleCheck } from "lucide-react";
import { Card } from "../components/ui";
import { countWords } from "../lib/format";
import { useQuestionTimers } from "./questionTimers";
import type { TaskProps } from "./shared";

export function EmailPrompt({ st }: { st: { scenario: string; recipient: string; subject?: string; requirements: string[] } }) {
  return (
    <Card className="p-6">
      <div className="text-xs font-semibold tracking-wider text-writing-600 uppercase">Scenario</div>
      <p className="mt-2 text-[15.5px] leading-7 text-slate-800">{st.scenario}</p>
      <div className="mt-5 text-sm font-semibold text-slate-900">In your email, do the following:</div>
      <ul className="mt-2 space-y-2">
        {st.requirements.map((r, i) => (
          <li key={i} className="flex gap-2.5 text-[15px] text-slate-700">
            <CircleCheck className="mt-0.5 size-[18px] shrink-0 text-writing-500" aria-hidden />
            {r}
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function DiscussionPrompt({ st }: { st: { course: string; professor: { name: string; text: string }; posts: { name: string; text: string }[] } }) {
  return (
    <div className="space-y-3">
      <Card className="p-5">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-full bg-slate-900 text-sm font-bold text-white">{st.professor.name.split(" ").pop()?.[0]}</span>
          <div>
            <div className="text-sm font-semibold text-slate-900">{st.professor.name}</div>
            <div className="text-xs text-slate-500">Professor · {st.course}</div>
          </div>
        </div>
        <p className="mt-3 text-[15px] leading-7 text-slate-800">{st.professor.text}</p>
      </Card>
      {st.posts.map((p, i) => (
        <Card key={p.name} className="ml-6 p-5">
          <div className="flex items-center gap-3">
            <span className={`grid size-9 place-items-center rounded-full text-sm font-bold text-white ${i % 2 ? "bg-writing-500" : "bg-reading-500"}`}>{p.name[0]}</span>
            <div className="text-sm font-semibold text-slate-900">{p.name}</div>
          </div>
          <p className="mt-2.5 text-[15px] leading-7 text-slate-700">{p.text}</p>
        </Card>
      ))}
    </div>
  );
}

export function WritingTask(props: TaskProps) {
  const { group, get, set } = props;
  const timing = useQuestionTimers(props)("response");
  const text = String(get("response") ?? "");
  const words = countWords(text);
  const isEmail = group.task === "email";
  const st = group.stimulus;

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <div className="lg:sticky lg:top-24 lg:self-start">{isEmail ? <EmailPrompt st={st} /> : <DiscussionPrompt st={st} />}</div>
      <Card className="flex min-h-[460px] flex-col overflow-hidden">
        {isEmail ? (
          <div className="space-y-1.5 border-b border-slate-200 px-5 py-3.5 text-sm">
            <div className="flex gap-3">
              <span className="w-16 text-slate-500">To</span>
              <span className="font-medium text-slate-900">{st.recipient}</span>
            </div>
            {st.subject && (
              <div className="flex gap-3">
                <span className="w-16 text-slate-500">Subject</span>
                <span className="font-medium text-slate-900">{st.subject}</span>
              </div>
            )}
          </div>
        ) : (
          <div className="border-b border-slate-200 px-5 py-3.5 text-sm font-semibold text-slate-900">Your reply to the discussion</div>
        )}
        <textarea
          value={text}
          onChange={(e) => set("response", e.target.value)}
          spellCheck={false}
          autoCorrect="off"
          aria-label={isEmail ? "Your email" : "Your discussion post"}
          placeholder={isEmail ? "Write your email here…" : "Write your post here…"}
          className="flex-1 resize-none px-5 py-4 text-[16px] leading-7 text-slate-900 placeholder:text-slate-400 focus:outline-none"
        />
        <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-5 py-2.5 text-[13px] text-slate-500">
          <span className="flex flex-wrap items-center gap-2 font-medium tabular-nums text-slate-700">{words} words {timing.timer}</span>
          <span>{isEmail ? "Cover every point in the list." : "Strong posts usually run 100+ words."} Spell check is off, as on test day.</span>
        </div>
      </Card>
    </div>
  );
}
