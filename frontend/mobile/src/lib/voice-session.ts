/**
 * The **web** build, explicitly.
 *
 * `@google/genai`'s root export resolves by condition — `browser`, `node`, or
 * a platform-agnostic `default`. Metro's conditions match none of the first
 * two, so React Native lands on the default, and the first call into
 * `live.connect` throws "This feature requires the web or Node specific
 * @google/genai implementation". React Native has `WebSocket`, so the web
 * build is the right one; naming the subpath takes the guesswork out of it.
 */
import { GoogleGenAI, type LiveServerMessage, type Session } from "@google/genai/web";

import { api } from "./api";
import {
  MicCapture,
  PcmPlayer,
  ensureMicPermission,
  isAudioSupported,
  unsupportedReason,
} from "./audio";
import { buildLiveConfig } from "./live-config";

export type VoiceState =
  | "idle"
  | "connecting"
  | "listening"
  | "thinking"
  | "speaking"
  | "error"
  | "reconnecting";

export interface VoiceCallbacks {
  onState: (s: VoiceState) => void;
  onUserText: (t: string) => void;
  onAssistantText: (t: string) => void;
  onToolResult: (name: string, result: unknown) => void;
  onError: (message: string) => void;
  /**
   * Loudness of whichever side currently holds the floor, 0–1.
   *
   * The orb is driven by this rather than by a timer, so what the user sees
   * pulsing is their own voice going out and the model's coming back. A dead
   * mic then looks dead instead of looking like it is listening.
   */
  onLevel?: (level: number) => void;
}

export interface VoiceSession {
  start: () => Promise<void>;
  interrupt: () => void;
  setMuted: (muted: boolean) => void;
  stop: () => void;
}

const MAX_RETRIES = 3;

/** Pull something human out of a CloseEvent / ErrorEvent / Error. */
function describeClose(e: unknown): string {
  if (!e || typeof e !== "object") return String(e ?? "");
  const ev = e as { reason?: string; message?: string; code?: number };
  const text = (ev.reason || ev.message || "").trim();
  if (text && ev.code) return `${text} (${ev.code})`;
  if (text) return text;
  return ev.code ? `close code ${ev.code}` : "";
}

export function createVoiceSession(
  sessionId: string,
  language: "ar" | "en",
  cb: VoiceCallbacks,
): VoiceSession {
  let session: Session | null = null;
  let mic: MicCapture | null = null;
  let player: PcmPlayer | null = null;
  let resumeHandle: string | null = null;
  let stopped = false;
  let muted = false;
  let failures = 0;
  let pendingUser = "";
  let pendingAssistant = "";
  /**
   * Why the socket last went away.
   *
   * The Live SDK reports a close through a callback that carries the code and
   * reason, and dropping it left the user with a bare "Lost the voice
   * connection." — no way to tell a dead network from an invalid model id or a
   * rejected token, which are the three things that actually go wrong here.
   */
  let lastCloseReason = "";

  function flushUser() {
    const t = pendingUser.trim();
    pendingUser = "";
    if (t) void api.voice.transcript(sessionId, "user", t).catch(() => undefined);
  }
  function flushAssistant() {
    const t = pendingAssistant.trim();
    pendingAssistant = "";
    if (t) void api.voice.transcript(sessionId, "assistant", t).catch(() => undefined);
  }

  async function handleToolCalls(
    calls: { id?: string; name?: string; args?: Record<string, unknown> }[],
  ) {
    const functionResponses = [];
    for (const fc of calls) {
      const name = fc.name ?? "";
      try {
        const r = await api.voice.toolCall(sessionId, name, fc.args ?? {});
        cb.onToolResult(name, r.result);
        functionResponses.push({ id: fc.id, name, response: { result: r.result } });
      } catch (e) {
        functionResponses.push({ id: fc.id, name, response: { error: String(e) } });
      }
    }
    session?.sendToolResponse({ functionResponses });
  }

  function onMessage(msg: LiveServerMessage) {
    const sc = msg.serverContent;
    if (sc?.inputTranscription?.text) {
      pendingUser += sc.inputTranscription.text;
      cb.onUserText(sc.inputTranscription.text);
    }
    if (sc?.outputTranscription?.text) {
      if (pendingUser) flushUser();
      pendingAssistant += sc.outputTranscription.text;
      cb.onAssistantText(sc.outputTranscription.text);
    }
    for (const part of sc?.modelTurn?.parts ?? []) {
      const data = part.inlineData?.data;
      if (data) {
        cb.onState("speaking");
        player?.enqueue(data);
      }
    }
    if (sc?.interrupted) {
      player?.flush();
      flushAssistant();
      cb.onState("listening");
    }
    if (sc?.turnComplete) {
      flushAssistant();
      cb.onState("listening");
    }
    if (msg.toolCall?.functionCalls?.length) {
      cb.onState("thinking");
      void handleToolCalls(msg.toolCall.functionCalls);
    }
    const nh = msg.sessionResumptionUpdate?.newHandle;
    if (nh) {
      resumeHandle = nh;
      void api.voice.resumption(sessionId, nh).catch(() => undefined);
    }
  }

  async function connect() {
    cb.onState("connecting");
    const { enabled } = await api.voice.config();
    if (!enabled) {
      cb.onError("Voice isn't enabled on the server.");
      cb.onState("error");
      return;
    }
    if (!isAudioSupported()) {
      cb.onError(unsupportedReason() ?? "Voice isn't available on this device.");
      cb.onState("error");
      return;
    }
    // Permission first, token second. Each mint opens a billable upstream
    // session, so a user who taps "Deny" must not have started one.
    if (!(await ensureMicPermission())) {
      cb.onError("Microphone access is off. Enable it in Settings to talk.");
      cb.onState("error");
      return;
    }

    const tok = await api.voice.token(sessionId, language);
    const ai = new GoogleGenAI({
      apiKey: tok.token,
      httpOptions: { apiVersion: "v1alpha" },
    });

    const config = buildLiveConfig(tok);
    if (resumeHandle) {
      (config as { sessionResumption?: { handle?: string } }).sessionResumption = {
        handle: resumeHandle,
      };
    }

    player = new PcmPlayer(tok.output_sample_rate, cb.onLevel);

    session = await ai.live.connect({
      model: tok.model,
      config,
      callbacks: {
        onopen: () => {
          failures = 0;
          cb.onState("listening");
          mic = new MicCapture(
            tok.input_sample_rate,
            (b64) => {
              session?.sendRealtimeInput({
                audio: { data: b64, mimeType: `audio/pcm;rate=${tok.input_sample_rate}` },
              });
            },
            cb.onLevel,
          );
          mic.setMuted(muted);
          void mic.start().catch((e: unknown) => {
            cb.onError(String(e));
            cb.onState("error");
          });
        },
        onmessage: onMessage,
        onerror: (e: unknown) => {
          lastCloseReason = describeClose(e);
          void retry();
        },
        onclose: (e: unknown) => {
          lastCloseReason = describeClose(e);
          if (!stopped) void retry();
        },
      },
    });
  }

  function teardownIO() {
    mic?.stop();
    mic = null;
    player?.close();
    player = null;
    try {
      session?.close();
    } catch {
      /* noop */
    }
    session = null;
  }

  async function retry() {
    if (stopped) return;
    failures += 1;
    teardownIO();
    if (failures > MAX_RETRIES) {
      cb.onError(
        lastCloseReason
          ? `Lost the voice connection — ${lastCloseReason}`
          : "Lost the voice connection.",
      );
      cb.onState("error");
      return;
    }
    cb.onState("reconnecting");
    try {
      await connect();
    } catch {
      setTimeout(() => void retry(), 1500);
    }
  }

  return {
    async start() {
      stopped = false;
      failures = 0;
      try {
        await connect();
      } catch (e) {
        cb.onError(String(e));
        cb.onState("error");
      }
    },
    interrupt() {
      player?.flush();
      cb.onState("listening");
    },
    setMuted(next: boolean) {
      muted = next;
      mic?.setMuted(next);
      if (next) cb.onLevel?.(0);
    },
    stop() {
      stopped = true;
      flushUser();
      flushAssistant();
      teardownIO();
      cb.onLevel?.(0);
      // Tell the backend the session is over so its concurrency slot is freed
      // immediately rather than at the duration cap. Best-effort: the server
      // expires stale sessions on its own if this never arrives.
      void api.voice.end(sessionId).catch(() => undefined);
      cb.onState("idle");
    },
  };
}
