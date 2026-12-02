import type { AudioRef, Voice } from "./types";

export const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

let voicesPromise: Promise<SpeechSynthesisVoice[]> | null = null;

function loadVoices(): Promise<SpeechSynthesisVoice[]> {
  if (!("speechSynthesis" in window)) return Promise.resolve([]);
  if (!voicesPromise) {
    voicesPromise = new Promise((resolve) => {
      const now = speechSynthesis.getVoices();
      if (now.length) return resolve(now);
      const timer = setTimeout(() => resolve(speechSynthesis.getVoices()), 1500);
      speechSynthesis.addEventListener(
        "voiceschanged",
        () => {
          clearTimeout(timer);
          resolve(speechSynthesis.getVoices());
        },
        { once: true },
      );
    });
  }
  return voicesPromise;
}

function pickVoice(all: SpeechSynthesisVoice[], kind: Voice): SpeechSynthesisVoice | undefined {
  const english = all.filter((v) => v.lang?.toLowerCase().startsWith("en"));
  const local = english.filter((v) => v.localService);
  const pool = local.length ? local : english;
  const pattern = kind === "female" ? /zira|aria|jenny|samantha|susan|hazel|female/i : /david|guy|mark|daniel|george|male/i;
  return pool.find((v) => pattern.test(v.name)) ?? pool[kind === "female" ? 0 : Math.min(1, pool.length - 1)];
}

/** Development fallback when pre-rendered audio is missing: read lines with the browser's voices. */
export async function speakLines(
  lines: { voice: Voice; text: string }[],
  signal?: AbortSignal,
  onLine?: (index: number) => void,
): Promise<void> {
  if (!("speechSynthesis" in window)) throw new Error("Speech is not available in this browser.");
  const voices = await loadVoices();
  speechSynthesis.cancel();
  for (let i = 0; i < lines.length; i++) {
    if (signal?.aborted) return;
    onLine?.(i);
    await new Promise<void>((resolve) => {
      const u = new SpeechSynthesisUtterance(lines[i].text);
      const v = pickVoice(voices, lines[i].voice);
      if (v) u.voice = v;
      u.rate = 0.95;
      u.onend = () => resolve();
      u.onerror = () => resolve();
      signal?.addEventListener(
        "abort",
        () => {
          speechSynthesis.cancel();
          resolve();
        },
        { once: true },
      );
      speechSynthesis.speak(u);
    });
    if (i < lines.length - 1) await sleep(400);
  }
}

export function playUrl(url: string, signal?: AbortSignal, onProgress?: (ratio: number) => void): Promise<void> {
  return new Promise((resolve, reject) => {
    const audio = new Audio(url);
    const stop = () => {
      audio.pause();
      audio.src = "";
    };
    audio.ontimeupdate = () => audio.duration && onProgress?.(audio.currentTime / audio.duration);
    audio.onended = () => resolve();
    audio.onerror = () => reject(new Error("Audio could not be played."));
    signal?.addEventListener(
      "abort",
      () => {
        stop();
        resolve();
      },
      { once: true },
    );
    audio.play().catch(reject);
  });
}

/** Play a prompt: recorded file if present, otherwise the browser's voice. */
export async function playPrompt(
  audio: AudioRef | null | undefined,
  tts: { voice: Voice; text: string }[] | null,
  signal?: AbortSignal,
  onProgress?: (ratio: number) => void,
): Promise<void> {
  if (audio?.url) return playUrl(audio.url, signal, onProgress);
  if (tts?.length) {
    await speakLines(tts, signal, (i) => onProgress?.(i / tts.length));
    onProgress?.(1);
  }
}

let ctx: AudioContext | null = null;

/** Short tone that marks the start of a response window. */
export async function beep(frequency = 880, ms = 180): Promise<void> {
  try {
    ctx ??= new AudioContext();
    if (ctx.state === "suspended") await ctx.resume();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.frequency.value = frequency;
    gain.gain.setValueAtTime(0.0001, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.25, ctx.currentTime + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + ms / 1000);
    osc.connect(gain).connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + ms / 1000 + 0.02);
    await sleep(ms + 60);
  } catch {
    /* audio output unavailable: continue silently */
  }
}
