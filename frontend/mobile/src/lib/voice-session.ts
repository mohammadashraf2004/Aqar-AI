import { GoogleGenAI, type LiveServerMessage, type Session } from "@google/genai";

import { api } from "./api";
import { MicCapture, PcmPlayer, isAudioSupported } from "./audio";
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
}

export interface VoiceSession {
  start: () => Promise<void>;
  interrupt: () => void;
  stop: () => void;
}

const MAX_RETRIES = 3;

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
  let failures = 0;
  let pendingUser = "";
  let pendingAssistant = "";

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
      cb.onError("Voice needs the web app on this device for now.");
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

    player = new PcmPlayer(tok.output_sample_rate);

    session = await ai.live.connect({
      model: tok.model,
      config,
      callbacks: {
        onopen: () => {
          failures = 0;
          cb.onState("listening");
          mic = new MicCapture(tok.input_sample_rate, (b64) => {
            session?.sendRealtimeInput({
              audio: { data: b64, mimeType: `audio/pcm;rate=${tok.input_sample_rate}` },
            });
          });
          void mic.start().catch((e: unknown) => {
            cb.onError(String(e));
            cb.onState("error");
          });
        },
        onmessage: onMessage,
        onerror: () => void retry(),
        onclose: () => {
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
      cb.onError("Lost the voice connection.");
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
    stop() {
      stopped = true;
      flushUser();
      flushAssistant();
      teardownIO();
      // Tell the backend the session is over so its concurrency slot is freed
      // immediately rather than at the duration cap. Best-effort: the server
      // expires stale sessions on its own if this never arrives.
      void api.voice.end(sessionId).catch(() => undefined);
      cb.onState("idle");
    },
  };
}
