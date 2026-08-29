/**
 * Web Audio backend for the Gemini Live session — Expo **web** only.
 *
 * `audio.native.ts` is the sibling Metro picks on iOS and Android; it
 * implements this exact surface on `react-native-audio-api`. Keep the two in
 * step: `voice-session.ts` imports `./audio` and must not care which one it
 * got.
 */

import { floatsToPcm16B64, frameLevel, pcm16B64ToFloats } from "./audio-codec";

export { b64ToBytes, bytesToB64 } from "./audio-codec";

export function isAudioSupported(): boolean {
  return (
    typeof globalThis.AudioContext !== "undefined" &&
    typeof navigator !== "undefined" &&
    !!navigator.mediaDevices?.getUserMedia
  );
}

/** Why voice can't run here, for the UI to show. `null` when it can. */
export function unsupportedReason(): string | null {
  return isAudioSupported() ? null : "This browser can't capture microphone audio.";
}

/**
 * On the web the permission prompt is `getUserMedia` itself, which `MicCapture`
 * already calls — so there is nothing to do ahead of time.
 */
export async function ensureMicPermission(): Promise<boolean> {
  return true;
}

/** Captures PCM16 mono at `sampleRate`, emitting base64 frames via `onFrame`. */
export class MicCapture {
  private ctx?: AudioContext;
  private stream?: MediaStream;
  private node?: ScriptProcessorNode;
  private source?: MediaStreamAudioSourceNode;
  private muted = false;

  constructor(
    private readonly sampleRate: number,
    private readonly onFrame: (b64: string) => void,
    private readonly onLevel?: (level: number) => void,
  ) {}

  async start(): Promise<void> {
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
    });
    this.ctx = new AudioContext({ sampleRate: this.sampleRate });
    this.source = this.ctx.createMediaStreamSource(this.stream);
    this.node = this.ctx.createScriptProcessor(4096, 1, 1);
    this.node.onaudioprocess = (e: AudioProcessingEvent) => {
      const f32 = e.inputBuffer.getChannelData(0);
      this.onLevel?.(this.muted ? 0 : frameLevel(f32));
      if (this.muted) return;
      this.onFrame(floatsToPcm16B64(f32));
    };
    this.source.connect(this.node);
    this.node.connect(this.ctx.destination);
  }

  /** Hold the line open but stop sending — the model keeps its turn state. */
  setMuted(muted: boolean): void {
    this.muted = muted;
  }

  stop(): void {
    this.node?.disconnect();
    this.source?.disconnect();
    this.stream?.getTracks().forEach((t) => t.stop());
    void this.ctx?.close();
  }
}

/** Gapless playback queue for PCM16 chunks at `sampleRate`. */
export class PcmPlayer {
  private readonly ctx: AudioContext;
  private cursor = 0;
  private sources: AudioBufferSourceNode[] = [];

  constructor(
    private readonly sampleRate: number,
    private readonly onLevel?: (level: number) => void,
  ) {
    this.ctx = new AudioContext({ sampleRate });
  }

  enqueue(b64: string): void {
    const f32 = pcm16B64ToFloats(b64);
    if (f32.length === 0) return;
    const buf = this.ctx.createBuffer(1, f32.length, this.sampleRate);
    buf.getChannelData(0).set(f32);
    const src = this.ctx.createBufferSource();
    src.buffer = buf;
    src.connect(this.ctx.destination);
    const startAt = Math.max(this.ctx.currentTime, this.cursor);
    src.start(startAt);
    this.cursor = startAt + buf.duration;
    this.sources.push(src);
    this.onLevel?.(frameLevel(f32));
    src.onended = () => {
      this.sources = this.sources.filter((s) => s !== src);
      if (this.sources.length === 0) this.onLevel?.(0);
    };
  }

  /** Barge-in: drop everything already scheduled. */
  flush(): void {
    for (const s of this.sources) {
      try {
        s.stop();
      } catch {
        /* already stopped */
      }
    }
    this.sources = [];
    this.cursor = this.ctx.currentTime;
    this.onLevel?.(0);
  }

  close(): void {
    this.flush();
    void this.ctx.close();
  }
}
