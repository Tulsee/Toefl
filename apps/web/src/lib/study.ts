import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./api";
import type { GrammarCategory, StudyTheme } from "./types";

export type Vocabulary = { themes: StudyTheme[]; known: string[] };

const VOCABULARY = ["study", "vocabulary"];

export function useVocabulary() {
  return useQuery({ queryKey: VOCABULARY, queryFn: () => api.get<Vocabulary>("/study/vocabulary"), staleTime: Infinity });
}

export function useGrammar() {
  return useQuery({
    queryKey: ["study", "grammar"],
    queryFn: () => api.get<{ categories: GrammarCategory[] }>("/study/grammar"),
    staleTime: Infinity,
  });
}

/** Mark a word as known or still learning. The list updates at once; a failed save reloads it from the server. */
export function useMarkKnown() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (args: { word: string; known: boolean }) => api.put<{ known: string[] }>("/study/vocabulary/known", args),
    onMutate: ({ word, known }) => {
      qc.setQueryData<Vocabulary>(VOCABULARY, (old) => {
        if (!old) return old;
        const next = old.known.filter((id) => id !== word);
        return { ...old, known: known ? [...next, word] : next };
      });
    },
    onError: () => void qc.invalidateQueries({ queryKey: VOCABULARY }),
  });
}

/** The word and its inflections: analyze → analyzed, account for → accounts for. Same rule as app/study.py. */
export function wordPattern(word: string): RegExp {
  const parts = word
    .toLowerCase()
    .split(/\s+/)
    .map((part) => part.slice(0, Math.max(4, part.length - 2)).replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\w*");
  return new RegExp(`\\b${parts.join("\\s+")}`, "i");
}

export const canSpeak = typeof window !== "undefined" && "speechSynthesis" in window;

/** Read a word aloud with an English voice installed on this computer (works offline). */
export function speak(text: string) {
  if (!canSpeak) return;
  const synth = window.speechSynthesis;
  synth.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  const voice = synth.getVoices().find((v) => v.lang.startsWith("en-US")) ?? synth.getVoices().find((v) => v.lang.startsWith("en"));
  if (voice) utterance.voice = voice;
  utterance.lang = voice?.lang ?? "en-US";
  utterance.rate = 0.9;
  synth.speak(utterance);
}

export const SKILL_LABEL: Record<string, string> = {
  word_order: "word order",
  questions: "questions",
  clauses: "clauses",
  modifiers: "modifiers",
  agreement: "agreement",
};
