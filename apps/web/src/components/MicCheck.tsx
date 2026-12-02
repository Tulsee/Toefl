import { CircleCheck, Mic, Volume2 } from "lucide-react";
import { useState } from "react";
import { beep, speakLines } from "../lib/audio";
import { micErrorMessage, useRecorder } from "../lib/useRecorder";
import { Button, cx } from "./ui";

/** Speaker check + 4-second microphone test with a live level meter and playback. */
export function MicCheck() {
  const rec = useRecorder();
  const [phase, setPhase] = useState<"idle" | "recording" | "done">("idle");
  const [url, setUrl] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [remaining, setRemaining] = useState(0);
  const [speakerOk, setSpeakerOk] = useState(false);

  const testSpeakers = async () => {
    await beep(660);
    await speakLines([{ voice: "female", text: "This is a sound check. If you can hear me, your speakers are working." }]).catch(() => undefined);
    setSpeakerOk(true);
  };

  const testMic = async () => {
    setError(null);
    try {
      setPhase("recording");
      const r = await rec.record(4000, setRemaining);
      if (url) URL.revokeObjectURL(url);
      setUrl(URL.createObjectURL(r.blob));
      setPhase("done");
    } catch (err) {
      setPhase("idle");
      setError(micErrorMessage(err));
    }
  };

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <div className="rounded-xl border border-slate-200 p-4">
        <div className="flex items-center gap-2 font-semibold text-slate-900">
          <Volume2 className="size-4 text-slate-500" /> Speakers or headphones
        </div>
        <p className="mt-1 text-sm text-slate-500">Play a short tone and a sentence.</p>
        <div className="mt-3 flex items-center gap-3">
          <Button variant="secondary" size="sm" onClick={testSpeakers}>
            Play test sound
          </Button>
          {speakerOk && (
            <span className="inline-flex items-center gap-1 text-sm text-emerald-600">
              <CircleCheck className="size-4" /> Played
            </span>
          )}
        </div>
      </div>
      <div className="rounded-xl border border-slate-200 p-4">
        <div className="flex items-center gap-2 font-semibold text-slate-900">
          <Mic className="size-4 text-slate-500" /> Microphone
        </div>
        <p className="mt-1 text-sm text-slate-500">Say a sentence for 4 seconds, then listen back.</p>
        <div className="mt-3 flex items-center gap-3">
          <Button variant="secondary" size="sm" onClick={testMic} disabled={phase === "recording"}>
            {phase === "recording" ? `Recording… ${Math.ceil(remaining / 1000)}s` : phase === "done" ? "Record again" : "Test microphone"}
          </Button>
          <div className="flex h-6 flex-1 items-end gap-0.5" aria-hidden>
            {Array.from({ length: 16 }).map((_, i) => (
              <span
                key={i}
                className={cx("w-1.5 rounded-full transition-all duration-75", rec.level * 16 > i ? "bg-emerald-500" : "bg-slate-200")}
                style={{ height: `${30 + (i % 4) * 18}%` }}
              />
            ))}
          </div>
        </div>
        {url && <audio className="mt-3 h-9 w-full" src={url} controls />}
        {error && <p className="mt-2 text-sm text-rose-600">{error}</p>}
      </div>
    </div>
  );
}
