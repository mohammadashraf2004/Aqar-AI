/**
 * Web Audio pipeline for the Gemini Live session.
 *
 * Runs as-is on Expo **web**. On native it needs a custom dev client plus a
 * Web-Audio implementation (`react-native-audio-api`) providing `AudioContext`
 * and `navigator.mediaDevices` — the call sites below stay the same.
 */

export function b64ToBytes(b64: string): Uint8Array {
  const bin = globalThis.atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

export function bytesToB64(bytes: Uint8Array): string {
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]!);
  return globalThis.btoa(bin);
}

export function isAudioSupported(): boolean {
  return (
    typeof globalThis.AudioContext !== "undefined" &&
    typeof navigator !== "undefined" &&
    !!navigator.mediaDevices?.getUserMedia
  );
}

/** Captures PCM16 mono at `sampleRate`, emitting base64 frames via `onFrame`. */
export class MicCapture {
  private ctx?: AudioContext;
  private stream?: MediaStream;
  private node?: ScriptProcessorNode;
  private source?: MediaStreamAudioSourceNode;

  constructor(
    private readonly sampleRate: number,
    private readonly onFrame: (b64: string) => void,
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
      const i16 = new Int16Array(f32.length);
      for (let i = 0; i < f32.length; i++) {
        const s = Math.max(-1, Math.min(1, f32[i]!));
        i16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
      }
      this.onFrame(bytesToB64(new Uint8Array(i16.buffer)));
    };
    this.source.connect(this.node);
    this.node.connect(this.ctx.destination);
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

  constructor(private readonly sampleRate: number) {
    this.ctx = new AudioContext({ sampleRate });
  }

  enqueue(b64: string): void {
    const bytes = b64ToBytes(b64);
    const usable = bytes.byteLength - (bytes.byteLength % 2);
    const i16 = new Int16Array(bytes.buffer, bytes.byteOffset, usable / 2);
    if (i16.length === 0) return;
    const buf = this.ctx.createBuffer(1, i16.length, this.sampleRate);
    const ch = buf.getChannelData(0);
    for (let i = 0; i < i16.length; i++) ch[i] = i16[i]! / 0x8000;
    const src = this.ctx.createBufferSource();
    src.buffer = buf;
    src.connect(this.ctx.destination);
    const startAt = Math.max(this.ctx.currentTime, this.cursor);
    src.start(startAt);
    this.cursor = startAt + buf.duration;
    this.sources.push(src);
    src.onended = () => {
      this.sources = this.sources.filter((s) => s !== src);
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
  }

  close(): void {
    this.flush();
    void this.ctx.close();
  }
}
