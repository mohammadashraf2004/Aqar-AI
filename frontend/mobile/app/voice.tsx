import { router } from "expo-router";
import { useEffect, useMemo, useState } from "react";
import { Pressable, View } from "react-native";

import { Button, Heading, Muted, Screen, Text } from "../src/components/ui";
import { api } from "../src/lib/api";
import { useAuth } from "../src/lib/auth-store";
import { useConversation } from "../src/lib/session";

type VoiceState =
  | "idle"
  | "connecting"
  | "listening"
  | "thinking"
  | "speaking"
  | "error"
  | "reconnecting";

/**
 * Voice screen scaffold (spec §11-14). The real-time Gemini Live audio pipeline
 * (mic capture, PCM streaming, tool-call relay, barge-in, resumption) plugs into
 * `startSession()`: it uses `api.voice.token()` for the ephemeral token, opens a
 * Live session with the returned `config`, and on each Gemini function call runs
 * `api.voice.toolCall(sessionId, name, args)` on the backend — the SAME tools
 * text chat uses. Property results render alongside the audio (§64).
 */
export default function VoiceScreen() {
  const authed = useAuth((s) => s.status === "authed");
  const sessionId = useConversation((s) => s.conversationId);
  const [state, setState] = useState<VoiceState>("idle");
  const [enabled, setEnabled] = useState<boolean | null>(null);

  useEffect(() => {
    api.voice
      .config()
      .then((c) => setEnabled(c.enabled))
      .catch(() => setEnabled(false));
  }, []);

  const label = useMemo<Record<VoiceState, string>>(
    () => ({
      idle: "Tap to start",
      connecting: "Connecting…",
      listening: "Listening…",
      thinking: "Thinking…",
      speaking: "Speaking…",
      error: "Something went wrong",
      reconnecting: "Connection lost. Reconnecting…",
    }),
    [],
  );

  async function startSession() {
    if (!authed) {
      router.push("/(auth)/sign-in");
      return;
    }
    setState("connecting");
    try {
      await api.voice.token(sessionId, "ar");
      setState("listening");
    } catch {
      setState("error");
    }
  }

  return (
    <Screen scroll={false}>
      <View className="flex-1 items-center justify-center gap-6">
        <Pressable
          onPress={() => (state === "idle" ? void startSession() : setState("listening"))}
          className={`h-40 w-40 items-center justify-center rounded-full ${
            state === "listening" ? "bg-ai-500" : state === "error" ? "bg-danger" : "bg-ink-900"
          }`}
          accessibilityRole="button"
          accessibilityLabel="Voice assistant"
        >
          <Text className="text-5xl">🎙</Text>
        </Pressable>
        <Heading>AI Assistant</Heading>
        <Muted>{label[state]}</Muted>
        {enabled === false && (
          <Muted className="px-8 text-center text-xs">
            Voice isn&apos;t configured on the server yet — text chat is available.
          </Muted>
        )}
        {state === "listening" && <Muted className="text-xs">Tap to interrupt</Muted>}
      </View>
      <Button label="Close" variant="ghost" onPress={() => router.back()} />
    </Screen>
  );
}
