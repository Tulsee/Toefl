import { useCallback, useEffect, useRef, useState } from "react";

export interface Recording {
  blob: Blob;
  mime: string;
  durationMs: number;
}

const CANDIDATES = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];

function pickMime(): string | undefined {
  if (typeof MediaRecorder === "undefined") return undefined;
  return CANDIDATES.find((m) => MediaRecorder.isTypeSupported(m));
}

export function micErrorMessage(err: unknown): string {
  const name = (err as { name?: string })?.name;
  if (name === "NotAllowedError" || name === "SecurityError")
    return "Microphone access was blocked. Allow it in the browser's address bar, then try again.";
  if (name === "NotFoundError") return "No microphone was found. Connect one and try again.";
  if (name === "NotReadableError") return "The microphone is being used by another app.";
  return "The microphone could not be started.";
}

/** One shared microphone stream; each call to record() captures one response. */
export function useRecorder() {
  const streamRef = useRef<MediaStream | null>(null);
  const ctxRef = useRef<AudioContext | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const activeRef = useRef<MediaRecorder | null>(null);
  const [level, setLevel] = useState(0);

  const ensure = useCallback(async () => {
    if (streamRef.current) return streamRef.current;
    if (!navigator.mediaDevices?.getUserMedia) throw Object.assign(new Error("unsupported"), { name: "NotSupported" });
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    streamRef.current = stream;
    const ctx = new AudioContext();
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 1024;
    ctx.createMediaStreamSource(stream).connect(analyser);
    ctxRef.current = ctx;
    analyserRef.current = analyser;
    return stream;
  }, []);

  const record = useCallback(
    async (maxMs: number, onTick?: (remainingMs: number) => void): Promise<Recording> => {
      const stream = await ensure();
      const mime = pickMime();
      const recorder = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      activeRef.current = recorder;
      const chunks: Blob[] = [];
      recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
      const started = performance.now();
      const buffer = new Uint8Array(1024);
      let raf = 0;
      let lastTick = -1;
      const tick = () => {
        const analyser = analyserRef.current;
        if (analyser) {
          analyser.getByteTimeDomainData(buffer);
          let sum = 0;
          for (const v of buffer) {
            const x = (v - 128) / 128;
            sum += x * x;
          }
          setLevel(Math.min(1, Math.sqrt(sum / buffer.length) * 5));
        }
        const remaining = Math.max(0, maxMs - (performance.now() - started));
        const bucket = Math.ceil(remaining / 100);
        if (bucket !== lastTick) {
          lastTick = bucket;
          onTick?.(remaining);
        }
        raf = requestAnimationFrame(tick);
      };
      return new Promise<Recording>((resolve, reject) => {
        const timer = window.setTimeout(() => recorder.state !== "inactive" && recorder.stop(), maxMs);
        recorder.onstop = () => {
          clearTimeout(timer);
          cancelAnimationFrame(raf);
          setLevel(0);
          activeRef.current = null;
          const type = recorder.mimeType || mime || "audio/webm";
          resolve({ blob: new Blob(chunks, { type }), mime: type, durationMs: performance.now() - started });
        };
        recorder.onerror = (event) => {
          clearTimeout(timer);
          cancelAnimationFrame(raf);
          reject(event);
        };
        recorder.start(250);
        tick();
      });
    },
    [ensure],
  );

  const stop = useCallback(() => {
    const r = activeRef.current;
    if (r && r.state !== "inactive") r.stop();
  }, []);

  const release = useCallback(() => {
    stop();
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    void ctxRef.current?.close();
    ctxRef.current = null;
    analyserRef.current = null;
  }, [stop]);

  useEffect(() => release, [release]);

  return { record, stop, release, ensure, level };
}
