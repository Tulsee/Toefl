import { useMutation } from "@tanstack/react-query";
import { api } from "../lib/api";
import { Button, Card } from "../components/ui";

type Result =
  | { kind: "writing"; word_count: number; paragraph_count: number; checklist: string[]; notes: { quote: string; tip: string }[] }
  | { kind: "speech"; segments: { start: number; end: number; text: string; uncertain: boolean }[];
      differences: { expected: string; heard: string }[] };

export function Coach({ sessionId, itemKey, speech }: { sessionId: string; itemKey: string; speech?: boolean }) {
  const run = useMutation({
    mutationFn: () => api.post<Result>(`/sessions/${sessionId}/coaching`, { item_key: itemKey }),
  });
  const result = run.data;
  return (
    <Card className="mt-3 space-y-3 p-4 text-sm text-slate-700">
      <Button size="sm" variant="secondary" loading={run.isPending} onClick={() => run.mutate()}>
        {speech ? "Transcribe recording locally" : "Get revision feedback"}
      </Button>
      {run.isError && <p role="alert" className="text-rose-700">{run.error.message}</p>}
      {result?.kind === "writing" && (
        <div className="space-y-2">
          <p>{result.word_count} words · {result.paragraph_count} paragraphs</p>
          <ul className="list-disc space-y-1 pl-5">
            {result.checklist.map((item) => <li key={item}>{item}</li>)}
          </ul>
          {result.notes.map((note) => (
            <p key={note.tip}>{note.quote && <q>{note.quote}</q>} {note.tip}</p>
          ))}
        </div>
      )}
      {result?.kind === "speech" && (
        <div className="space-y-2">
          {!result.segments.length && <p>Speech could not be detected. Listen to your recording to check it.</p>}
          {result.segments.map((segment) => (
            <p key={segment.start}><span className="font-mono text-xs">{segment.start}s</span> {segment.text}
              {segment.uncertain && <span className="text-amber-800"> · uncertain, check against the audio</span>}
            </p>
          ))}
          {result.differences.map((diff, index) => (
            <p key={index}>Reference: <strong>{diff.expected || "—"}</strong> · Transcript: <strong>{diff.heard || "—"}</strong></p>
          ))}
          <p className="text-xs text-slate-500">The transcript can mishear words. Use your recording and task rubric to judge delivery.</p>
        </div>
      )}
    </Card>
  );
}
