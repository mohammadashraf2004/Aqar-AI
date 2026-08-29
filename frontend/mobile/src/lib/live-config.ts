// Web build — see the note in `voice-session.ts`.
import { type LiveConnectConfig, Modality } from "@google/genai/web";

import type { VoiceTokenResponse } from "@re/shared";

type Dict = Record<string, unknown>;

/**
 * The backend mints a Python-SDK-shaped `config` (snake_case) whose tool
 * `parameters` are raw JSON Schema. Rebuild it into the JS SDK's
 * `LiveConnectConfig` here — renaming only the wrapper keys, never touching a
 * tool declaration's `parameters`.
 */
export function buildLiveConfig(tok: VoiceTokenResponse): LiveConnectConfig {
  const c = (tok.config ?? {}) as Dict;
  const speech = c.speech_config as Dict | undefined;
  const voiceName =
    (((speech?.voice_config as Dict | undefined)?.prebuilt_voice_config as Dict | undefined)
      ?.voice_name as string | undefined) ?? tok.voice;
  const rawTools = (c.tools ?? []) as Dict[];

  const config = {
    responseModalities: [Modality.AUDIO],
    systemInstruction: c.system_instruction as string | undefined,
    speechConfig: {
      voiceConfig: { prebuiltVoiceConfig: { voiceName } },
    },
    tools: rawTools.map((t) => ({
      functionDeclarations: (t.function_declarations ?? t.functionDeclarations) as unknown[],
    })),
    inputAudioTranscription: {},
    outputAudioTranscription: {},
    sessionResumption: {} as { handle?: string },
    realtimeInputConfig: { automaticActivityDetection: {} },
  };

  return config as unknown as LiveConnectConfig;
}
