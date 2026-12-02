import { Check, Play, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { speakLines } from "../lib/audio";
import type { AudioRef, TtsLine } from "../lib/types";
import { cx } from "./ui";

interface Props {
  audio?: AudioRef | null;
  tts?: TtsLine[] | null;
  allowReplay: boolean;
  initiallyPlayed?: boolean;
  onEnded?: () => void;
  label?: string;
}

function Equalizer() {
  return (
    <span className="flex h-5 items-end gap-[3px]" aria-hidden>
      {[0, 1, 2, 3].map((i) => (
        <span key={i} className="w-[3px] origin-bottom animate-eq rounded-full bg-white" style={{ height: "100%", animationDelay: `${i * 0.15}s` }} />
      ))}
    </span>
  );
}

/** Listening stimulus player. In test mode it plays once, like the real exam. */
export function AudioClip({ audio, tts, allowReplay, initiallyPlayed = false, onEnded, label = "Audio" }: Props) {
  const [state, setState] = useState<"idle" | "playing" | "done">(initiallyPlayed ? "done" : "idle");
  const [progress, setProgress] = useState(initiallyPlayed ? 1 : 0);
  const [error, setError] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(
    () => () => {
      audioRef.current?.pause();
      abortRef.current?.abort();
    },
    [],
  );

  const finish = () => {
    setProgress(1);
    setState("done");
    onEnded?.();
  };

  const play = async () => {
    setError(null);
    setState("playing");
    setProgress(0);
    if (audio?.url) {
      const el = audioRef.current ?? new Audio(audio.url);
      audioRef.current = el;
      el.currentTime = 0;
      el.ontimeupdate = () => el.duration && setProgress(el.currentTime / el.duration);
      el.onended = finish;
      try {
        await el.play();
      } catch {
        setState("idle");
        setError("The audio could not start. Check your speakers and try again.");
      }
    } else if (tts?.length) {
      const ac = new AbortController();
      abortRef.current = ac;
      try {
        await speakLines(tts, ac.signal, (i) => setProgress(i / tts.length));
        if (!ac.signal.aborted) finish();
      } catch {
        setState("idle");
        setError("Speech is not available in this browser.");
      }
    }
  };

  const canPlay = state === "idle" || (state === "done" && allowReplay);
  const status =
    state === "playing" ? "Playing…" : state === "done" ? (allowReplay ? "Finished · replay available" : "Played") : "Press play when you're ready";

  return (
    <div className="rounded-2xl border border-listening-200 bg-linear-to-br from-listening-50 to-white p-4 sm:p-5">
      <div className="flex items-center gap-4">
        <button
          type="button"
          onClick={play}
          disabled={!canPlay}
          className={cx(
            "grid size-14 shrink-0 place-items-center rounded-full text-white transition",
            state === "playing" ? "bg-listening-600 shadow-lg shadow-listening-600/30" : "bg-listening-600 shadow-lg shadow-listening-600/25 hover:bg-listening-700",
            "disabled:shadow-none",
            state === "done" && !allowReplay && "bg-slate-300",
          )}
          aria-label={state === "done" ? "Replay audio" : "Play audio"}
        >
          {state === "playing" ? <Equalizer /> : state === "done" && !allowReplay ? <Check className="size-6" /> : state === "done" ? <RotateCcw className="size-5" /> : <Play className="ml-0.5 size-6 fill-current" />}
        </button>
        <div className="min-w-0 flex-1">
          <div className="flex items-baseline justify-between gap-3 text-sm">
            <span className="font-semibold text-slate-900">{label}</span>
            <span className="text-[13px] text-slate-500">{status}</span>
          </div>
          <div className="mt-2.5 h-1.5 overflow-hidden rounded-full bg-listening-100">
            <div className="h-full rounded-full bg-listening-500 transition-[width] duration-300" style={{ width: `${progress * 100}%` }} />
          </div>
          <div className="mt-2 text-xs text-slate-500">
            {allowReplay ? "Practice mode: you can replay." : "Test mode: the audio plays once."}
            {!audio && tts && " Using your browser's voice (run setup to render studio audio)."}
          </div>
        </div>
      </div>
      {error && <p className="mt-3 text-sm text-rose-600">{error}</p>}
    </div>
  );
}
