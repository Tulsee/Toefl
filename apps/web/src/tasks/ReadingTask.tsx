import { Card } from "../components/ui";
import { paragraphs } from "../lib/format";
import { useQuestionTimers } from "./questionTimers";
import { ChoiceQuestion, DailyText, type TaskProps } from "./shared";

export function ReadingTask(props: TaskProps) {
  const { group, get, set } = props;
  const timing = useQuestionTimers(props);
  const st = group.stimulus as { format: string; heading?: string; text: string };
  const academic = group.task === "academic_passage";

  const questions = (
    <div className="space-y-4">
      {group.items.map((item, i) => (
        <ChoiceQuestion key={item.id} item={item} number={group.items.length > 1 ? i + 1 : undefined} value={get(item.id) as string | undefined} onChange={(v) => set(item.id, v)} timing={timing(item.id)} />
      ))}
    </div>
  );

  if (academic) {
    return (
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="p-6 sm:p-7 lg:sticky lg:top-24 lg:max-h-[calc(100vh-12rem)] lg:overflow-y-auto">
          <div className="text-xs font-semibold tracking-wider text-reading-600 uppercase">Academic passage</div>
          <h2 className="mt-1.5 text-xl font-semibold tracking-tight text-slate-900">{st.heading ?? group.title}</h2>
          <div className="mt-4 space-y-4 text-[16px] leading-8 text-slate-800">
            {paragraphs(st.text).map((p, i) => (
              <p key={i}>
                <span className="mr-2 text-xs font-semibold text-slate-400 select-none">{i + 1}</span>
                {p}
              </p>
            ))}
          </div>
        </Card>
        {questions}
      </div>
    );
  }

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <div className="lg:sticky lg:top-24 lg:self-start">
        <DailyText format={st.format} heading={st.heading} text={st.text} />
      </div>
      {questions}
    </div>
  );
}
