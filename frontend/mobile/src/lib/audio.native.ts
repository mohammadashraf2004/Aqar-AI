/**
 * Native audio backend for the Gemini Live session (iOS + Android).
 *
 * Metro picks this file over `audio.ts` on device; the exported surface is
 * identical, so `voice-session.ts` never learns which backend it got.
 *
 * It runs on `react-native-audio-api` — Software Mansion's Web Audio
 * implementation for React Native — because the Live protocol needs two things
 * `expo-audio` does not offer: raw PCM frames off the microphone while
 * recording, and a queue you can *drop mid-sentence* for barge-in. The former
 * is `AudioRecorder.onAudioReady`, the latter `AudioBufferQueueSourceNode`.
 *
 * ## Why the module is loaded through `require`, not `import`
 *
 * It ships native code, so it does not exist inside Expo Go. A static import
 * would throw while this module was still evaluating and take down every
 * screen that (transitively) imports it, exactly the way `Intl.RelativeTimeFormat`
 * once did — see `docs/DEV_ENVIRONMENT.md` §3. Loaded lazily and guarded, Expo
 * Go keeps running the whole app and only voice reports itself unavailable.
 * Voice needs the development build.
 */

import { floatsToPcm16B64, frameLevel, pcm16B64ToFloats } from "./audio-codec";

export { b64ToBytes, bytesToB64 } from "./audio-codec";

/* ── Lazy module handle ──────────────────────────────────────────────────── */

type NativeAudioModule = typeof import("react-native-audio-api");

let mod: NativeAudioModule | null | undefined;

/**
 * The JSI globals the library installs from its native side.
 *
 * Checking these is the only reliable test. The module's own entry point
 * throws `AudioApiError: the native module could not be found` when it can't
 * install — but Metro reports that error and still hands back a
 * partly-populated namespace, so a bare try/catch around `require` sees a
 * non-null module and concludes everything is fine. It then failed one step
 * later, on a permission call, and told the user their microphone was switched
 * off in Settings — the one explanation that was not true.
 *
 * These are the same names the library checks in its own `#verifyInstallation`.
 */
const JSI_GLOBALS = ["createAudioContext", "createAudioRecorder"] as const;

function installed(): boolean {
  const g = globalThis as unknown as Record<string, unknown>;
  return JSI_GLOBALS.every((name) => g[name] != null);
}

function audioApi(): NativeAudioModule | null {
  if (mod !== undefined) return mod;
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const m = require("react-native-audio-api") as NativeAudioModule;
    mod = m && typeof m.AudioContext === "function" && installed() ? m : null;
  } catch {
    mod = null;
  }
  return mod;
}

export function isAudioSupported(): boolean {
  return audioApi() !== null;
}

/** Why voice can't run here, for the UI to show. `null` when it can. */
export function unsupportedReason(): string | null {
  return isAudioSupported()
    ? null
    : "Voice needs the development build of the app — Expo Go can't open the microphone.";
}

/**
 * Ask for the microphone before connecting.
 *
 * Deliberately ahead of `MicCapture.start()`: the Live socket bills from the
 * moment it opens, so a user who declines should never have cost a session.
 */
export async function ensureMicPermission(): Promise<boolean> {
  const api = audioApi();
  // Callers check `isAudioSupported()` first; this is only a guard so a missing
  // module can never be reported as a denied permission.
  if (!api) return false;
  const manager = api.AudioManager;
  const current = await manager.checkRecordingPermissions();
  if (current === "Granted") return true;
  return (await manager.requestRecordingPermissions()) === "Granted";
}

/**
 * Route audio for a two-way conversation: capture and playback at once, out of
 * the speaker rather than the earpiece, with other apps ducked.
 *
 * `voiceChat` is the mode that turns on the platform echo canceller — without
 * it the model hears itself through the speaker and interrupts its own turn.
 */
function configureSession(api: NativeAudioModule): void {
  api.AudioManager.setAudioSessionOptions({
    iosCategory: "playAndRecord",
    iosMode: "voiceChat",
    iosOptions: ["defaultToSpeaker", "allowBluetoothHFP", "duckOthers"],
  });
  void api.AudioManager.setAudioSessionActivity(true);
}

/* ── Capture ─────────────────────────────────────────────────────────────── */

/** Captures PCM16 mono at `sampleRate`, emitting base64 frames via `onFrame`. */
export class MicCapture {
  private recorder: InstanceType<NativeAudioModule["AudioRecorder"]> | null = null;
  private muted = false;

  constructor(
    private readonly sampleRate: number,
    private readonly onFrame: (b64: string) => void,
    private readonly onLevel?: (level: number) => void,
  ) {}

  async start(): Promise<void> {
    const api = audioApi();
    if (!api) throw new Error("Native audio module unavailable.");
    if (!(await ensureMicPermission())) throw new Error("Microphone permission denied.");

    configureSession(api);

    const recorder = new api.AudioRecorder();
    this.recorder = recorder;
    recorder.onAudioReady(
      // ~64ms per frame at 16kHz. Small enough that barge-in feels immediate,
      // large enough that the bridge isn't crossed on every few milliseconds.
      { sampleRate: this.sampleRate, bufferLength: 1024, channelCount: 1 },
      ({ buffer }: { buffer: { getChannelData: (c: number) => Float32Array } }) => {
        const f32 = buffer.getChannelData(0);
        this.onLevel?.(this.muted ? 0 : frameLevel(f32));
        if (this.muted) return;
        this.onFrame(floatsToPcm16B64(f32));
      },
    );
    const started = await recorder.start();
    if (started.status === "error") throw new Error(started.message);
  }

  /** Hold the line open but stop sending — the model keeps its turn state. */
  setMuted(muted: boolean): void {
    this.muted = muted;
  }

  stop(): void {
    const recorder = this.recorder;
    this.recorder = null;
    if (!recorder) return;
    try {
      recorder.clearOnAudioReady();
      recorder.stop();
    } catch {
      /* already torn down */
    }
    void audioApi()?.AudioManager.setAudioSessionActivity(false);
  }
}

/* ── Playback ────────────────────────────────────────────────────────────── */

/**
 * Gapless playback queue for PCM16 chunks at `sampleRate`.
 *
 * `AudioBufferQueueSourceNode` schedules back-to-back on the audio thread, so
 * unlike the web backend there is no cursor arithmetic here — and `clearBuffers`
 * is what makes barge-in instant instead of "after the current chunk".
 */
export class PcmPlayer {
  private readonly ctx: InstanceType<NativeAudioModule["AudioContext"]> | null;
  private queue: InstanceType<NativeAudioModule["AudioBufferQueueSourceNode"]> | null = null;
  private pending = 0;

  constructor(
    private readonly sampleRate: number,
    private readonly onLevel?: (level: number) => void,
  ) {
    const api = audioApi();
    if (!api) {
      this.ctx = null;
      return;
    }
    this.ctx = new api.AudioContext({ sampleRate });
    this.queue = this.ctx.createBufferQueueSource();
    this.queue.connect(this.ctx.destination);
    this.queue.onBufferEnded = () => {
      this.pending = Math.max(0, this.pending - 1);
      if (this.pending === 0) this.onLevel?.(0);
    };
    // `start(when = 0, offset = -1)` — then `if (offset && offset < 0) throw`.
    // react-native-audio-api 0.13.3 rejects its own default, so calling
    // `start()` with no arguments always raises
    // `RangeError: offset must be a finite non-negative number: -1`.
    // Pass the offset explicitly; 0 is "from the top of the buffer", which is
    // what a live queue wants anyway.
    this.queue.start(0, 0);
  }

  enqueue(b64: string): void {
    const ctx = this.ctx;
    const queue = this.queue;
    if (!ctx || !queue) return;
    const f32 = pcm16B64ToFloats(b64);
    if (f32.length === 0) return;
    const buf = ctx.createBuffer(1, f32.length, this.sampleRate);
    buf.copyToChannel(f32, 0);
    queue.enqueueBuffer(buf);
    this.pending += 1;
    this.onLevel?.(frameLevel(f32));
  }

  /** Barge-in: drop everything already scheduled. */
  flush(): void {
    this.pending = 0;
    try {
      this.queue?.clearBuffers();
    } catch {
      /* nothing queued */
    }
    this.onLevel?.(0);
  }

  close(): void {
    this.flush();
    try {
      this.queue?.stop();
      this.queue?.disconnect();
    } catch {
      /* already stopped */
    }
    this.queue = null;
    void this.ctx?.close();
  }
}
