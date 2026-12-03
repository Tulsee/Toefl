import { useMutation } from "@tanstack/react-query";
import { api } from "../lib/api";
import { Button, Card, Pill } from "../components/ui";

type WritingCheck = { label: string; found: boolean; quote: string; tip: string };

type Result =
  | { kind: "writing"; word_count: number; paragraph_count: number; sentence_count?: number; checklist: string[];
      checks?: WritingCheck[]; notes: { quote: string; tip: string }[] }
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
        <div className="space-y-3">
          <p>
            {result.word_count} words · {result.paragraph_count} paragraphs
            {result.sentence_count !== undefined && <> · {result.sentence_count} sentences</>}
          </p>
          {result.checks?.length ? (
            <ul className="space-y-2">
              {result.checks.map((check, index) => (
                <li key={index} className="rounded-lg border border-slate-200 px-3 py-2">
                  <div className="flex items-start justify-between gap-3">
                    <span className="font-medium text-slate-800">{check.label}</span>
                    <Pill tone={check.found ? "emerald" : "amber"}>{check.found ? "Found" : "Not found"}</Pill>
                  </div>
                  {check.quote && <p className="mt-1 text-slate-600"><q>{check.quote}</q></p>}
                  <p className="mt-1 text-xs text-slate-500">{check.tip}</p>
                </li>
              ))}
            </ul>
          ) : (
            <ul className="list-disc space-y-1 pl-5">
              {result.checklist.map((item) => <li key={item}>{item}</li>)}
            </ul>
          )}
          {result.notes.map((note, index) => (
            <p key={index}>{note.quote && <q>{note.quote}</q>} {note.tip}</p>
          ))}
          <p className="text-xs text-slate-500">
            These checks look for patterns in your text. They point to places to revise and are not a score.
          </p>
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
