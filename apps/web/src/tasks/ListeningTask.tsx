import { Headphones } from "lucide-react";
import { useState } from "react";
import { AudioClip } from "../components/AudioClip";
import { Card } from "../components/ui";
import { useQuestionTimers } from "./questionTimers";
import { ChoiceQuestion, type TaskProps } from "./shared";

const LABEL: Record<string, string> = {
  choose_response: "Listen to the speaker",
  conversation: "Conversation",
  announcement: "Announcement",
  academic_talk: "Academic talk",
};

export function ListeningTask(props: TaskProps) {
  const { sessionId, group, mode, get, set } = props;
  const st = group.stimulus as {
    setting: string;
    speakers: { name: string; voice: string }[];
    audio: { url: string } | null;
    tts: { speaker: string; voice: "female" | "male"; text: string }[] | null;
  };
  const playedKey = `played:${sessionId}:${group.id}`;
  const [played, setPlayed] = useState(() => localStorage.getItem(playedKey) === "1");
  const [reveal, setReveal] = useState(false);
  const showQuestions = played || reveal;
  const timing = useQuestionTimers(props, showQuestions);
  const single = group.task === "choose_response";

  const onEnded = () => {
    localStorage.setItem(playedKey, "1");
    setPlayed(true);
  };

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <Card className="p-5 sm:p-6">
        <p className="text-[15px] text-slate-600">{st.setting}</p>
        <div className="mt-4">
          <AudioClip audio={st.audio} tts={st.tts} allowReplay={mode === "guided"} initiallyPlayed={played} onEnded={onEnded} label={LABEL[group.task] ?? "Audio"} />
        </div>
        {st.speakers.length > 1 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {st.speakers.map((s) => (
              <span key={s.name} className="inline-flex items-center gap-2 rounded-full bg-slate-100 py-1 pr-3 pl-1 text-[13px] font-medium text-slate-700">
                <span className={`grid size-6 place-items-center rounded-full text-[11px] font-bold text-white ${s.voice === "female" ? "bg-listening-500" : "bg-slate-700"}`}>
                  {s.name[0]}
                </span>
                {s.name}
              </span>
            ))}
          </div>
        )}
      </Card>

      {showQuestions ? (
        <div className="animate-fade-in space-y-4">
          {group.items.map((item, i) => (
            <ChoiceQuestion key={item.id} item={item} number={single ? undefined : i + 1} value={get(item.id) as string | undefined} onChange={(v) => set(item.id, v)} timing={timing(item.id)} />
          ))}
        </div>
      ) : (
        <div className="flex flex-col items-center rounded-2xl border border-dashed border-slate-300 bg-white/60 px-6 py-10 text-center">
          <Headphones className="size-6 text-slate-400" aria-hidden />
          <p className="mt-2 text-sm text-slate-600">{single ? "The answer choices" : "The questions"} appear when the audio finishes.</p>
          {mode === "guided" && (
            <button onClick={() => setReveal(true)} className="mt-2 text-sm font-semibold text-indigo-600 hover:text-indigo-500">
              Show them now
            </button>
          )}
        </div>
      )}
    </div>
  );
}
