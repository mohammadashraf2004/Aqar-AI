import { router } from "expo-router";
import { Mic, Square, X } from "lucide-react-native";
import { useEffect, useMemo, useRef, useState } from "react";
import { Animated, Easing, FlatList, Pressable, ScrollView, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { colors } from "@re/shared";

import { Touchable } from "../src/components/native";
import {
  PropertyCardCompact,
  RAIL_CARD_WIDTH,
  type CardData,
} from "../src/components/property";
import { Display, Muted, Text } from "../src/components/ui";
import { api } from "../src/lib/api";
import { useAuth } from "../src/lib/auth-store";
import { voiceToolCards } from "../src/lib/chat";
import { haptic } from "../src/lib/haptics";
import { useConversation } from "../src/lib/session";
import { createVoiceSession, type VoiceSession, type VoiceState } from "../src/lib/voice-session";

type Line = { role: "user" | "assistant"; text: string };

/** Orb appearance per state — colour + label carry the state, never colour alone. */
const ORB: Record<VoiceState, { bg: string; ring: string; label: string; hint?: string }> = {
  idle: { bg: colors.ink[900], ring: "rgba(11,18,32,0.10)", label: "Tap to start" },
  connecting: { bg: colors.ink[700], ring: "rgba(30,41,59,0.12)", label: "Connecting…" },
  listening: {
    bg: colors.ai[600],
    ring: "rgba(124,58,237,0.16)",
    label: "Listening",
    hint: "Speak naturally — Arabic or English",
  },
  thinking: { bg: colors.accent[700], ring: "rgba(3,105,161,0.16)", label: "Thinking…" },
  speaking: {
    bg: colors.brand[700],
    ring: "rgba(15,118,110,0.16)",
    label: "Speaking",
    hint: "Tap to interrupt",
  },
  error: { bg: colors.danger[600], ring: "rgba(220,38,38,0.14)", label: "Something went wrong" },
  reconnecting: {
    bg: colors.warning[600],
    ring: "rgba(217,119,6,0.16)",
    label: "Reconnecting…",
  },
};

export default function VoiceScreen() {
  const authed = useAuth((s) => s.status === "authed");
  const sessionId = useConversation((s) => s.conversationId);
  const [state, setState] = useState<VoiceState>("idle");
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [lines, setLines] = useState<Line[]>([]);
  const [results, setResults] = useState<CardData[]>([]);
  const sessionRef = useRef<VoiceSession | null>(null);
  const scroller = useRef<ScrollView>(null);

  // `useAnimatedValue` only exists in RN 0.77+; this project is on 0.76.
  const pulse = useRef(new Animated.Value(0)).current;
  const active = state === "listening" || state === "speaking";

  useEffect(() => {
    api.voice
      .config()
      .then((c) => setEnabled(c.enabled))
      .catch(() => setEnabled(false));
    return () => sessionRef.current?.stop();
  }, []);

  // Breathing halo while the mic or speaker is live. Loop stops when inactive,
  // so a still screen costs nothing (and respects reduced-motion by holding).
  useEffect(() => {
    if (!active) {
      pulse.stopAnimation();
      pulse.setValue(0);
      return;
    }
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, {
          toValue: 1,
          duration: 1400,
          easing: Easing.inOut(Easing.ease),
          useNativeDriver: true,
        }),
        Animated.timing(pulse, {
          toValue: 0,
          duration: 1400,
          easing: Easing.inOut(Easing.ease),
          useNativeDriver: true,
        }),
      ]),
    );
    loop.start();
    return () => loop.stop();
  }, [active, pulse]);

  useEffect(() => {
    scroller.current?.scrollToEnd({ animated: true });
  }, [lines, results]);

  // Hands-free by design: the user may not be looking at the screen, so each
  // state change is announced through touch as well as colour.
  const prevState = useRef<VoiceState>("idle");
  useEffect(() => {
    if (state === prevState.current) return;
    if (state === "listening" && prevState.current === "connecting") haptic.success();
    else if (state === "speaking") haptic.select();
    else if (state === "error") haptic.error();
    else if (state === "reconnecting") haptic.tap();
    prevState.current = state;
  }, [state]);

  const look = useMemo(() => ORB[state], [state]);
  console.log("PROBE look.bg=", JSON.stringify(look?.bg), "ink900=", JSON.stringify(colors.ink[900]), "state=", state);

  function push(role: "user" | "assistant", text: string) {
    setLines((xs) => {
      const last = xs[xs.length - 1];
      if (last && last.role === role) {
        return [...xs.slice(0, -1), { role, text: last.text + text }];
      }
      return [...xs, { role, text }];
    });
  }

  async function startSession() {
    if (!authed) {
      router.push("/(auth)/sign-in");
      return;
    }
    setLines([]);
    setResults([]);
    const s = createVoiceSession(sessionId, "ar", {
      onState: setState,
      onUserText: (t) => push("user", t),
      onAssistantText: (t) => push("assistant", t),
      onToolResult: (name, result) => {
        const cards = voiceToolCards(name, result);
        if (cards.length > 0) setResults(cards);
      },
      onError: () => setState("error"),
    });
    sessionRef.current = s;
    await s.start();
  }

  function onOrbPress() {
    haptic.press();
    if (state === "idle" || state === "error") void startSession();
    else if (state === "speaking") sessionRef.current?.interrupt();
  }

  function close() {
    sessionRef.current?.stop();
    router.back();
  }

  const haloScale = pulse.interpolate({ inputRange: [0, 1], outputRange: [1, 1.28] });
  const haloOpacity = pulse.interpolate({ inputRange: [0, 1], outputRange: [0.55, 0] });

  return (
    <SafeAreaView edges={["top", "bottom"]} className="flex-1 bg-surface-50">
      {/* Close */}
      <View className="flex-row justify-end px-5 pt-2">
        <Touchable
          onPress={close}
          feedback="tap"
          borderless
          accessibilityLabel="Close voice assistant"
          style={{
            height: 44,
            width: 44,
            borderRadius: 999,
            alignItems: "center",
            justifyContent: "center",
            backgroundColor: colors.surface[100],
          }}
        >
          <X size={20} color={colors.ink[600]} strokeWidth={2} />
        </Touchable>
      </View>

      {/* Orb */}
      <View className="items-center gap-4 px-6 pb-6 pt-2">
        <View className="h-40 w-40 items-center justify-center">
          {active && (
            <Animated.View
              pointerEvents="none"
              style={{
                position: "absolute",
                height: 136,
                width: 136,
                borderRadius: 999,
                backgroundColor: look.ring,
                transform: [{ scale: haloScale }],
                opacity: haloOpacity,
              }}
            />
          )}
          <View
            style={{
              position: "absolute",
              left: 0,
              top: 0,
              height: 40,
              width: 40,
              borderRadius: 8,
              backgroundColor: "magenta",
            }}
          />
          <Pressable
            onPress={onOrbPress}
            cssInterop={false}
            style={({ pressed }) => ({
              height: 132,
              width: 132,
              borderRadius: 999,
              backgroundColor: "red",
              alignItems: "center",
              justifyContent: "center",
              opacity: pressed ? 0.88 : 1,
              shadowColor: look.bg,
              shadowOpacity: 0.35,
              shadowRadius: 28,
              shadowOffset: { width: 0, height: 12 },
              elevation: 10,
            })}
            accessibilityRole="button"
            accessibilityLabel={
              state === "speaking" ? "Interrupt the assistant" : "Start voice assistant"
            }
            accessibilityState={{ busy: state === "connecting" || state === "thinking" }}
          >
            {state === "speaking" ? (
              <Square size={34} color="#FFFFFF" strokeWidth={2} fill="#FFFFFF" />
            ) : (
              <Mic size={44} color="#FFFFFF" strokeWidth={1.75} />
            )}
          </Pressable>
        </View>

        <View className="items-center gap-1">
          <Display className="text-center">{look.label}</Display>
          {look.hint && <Muted className="text-center">{look.hint}</Muted>}
          {enabled === false && (
            <Muted className="mt-1 px-8 text-center">
              Voice isn&apos;t configured on the server yet — text chat is available.
            </Muted>
          )}
        </View>
      </View>

      {/* Transcript + live results */}
      <ScrollView
        ref={scroller}
        className="flex-1"
        contentContainerStyle={{ paddingHorizontal: 20, paddingBottom: 24 }}
        showsVerticalScrollIndicator={false}
      >
        {lines.map((l, i) => (
          <View
            key={i}
            className={`mb-2 max-w-[86%] px-4 py-2.5 ${
              l.role === "user"
                ? "self-end rounded-lg rounded-br-xs bg-ink-900"
                : "self-start rounded-lg rounded-bl-xs border border-surface-200 bg-surface-0"
            }`}
          >
            <Text
              className={`text-base leading-6 ${
                l.role === "user" ? "text-white" : "text-ink-800"
              }`}
            >
              {l.text}
            </Text>
          </View>
        ))}

      </ScrollView>

      {/* Results ride in a rail pinned above the safe area — the user is
          talking, so they should never have to scroll to find them. */}
      {results.length > 0 && (
        <View className="border-t border-surface-200 pt-3">
          <FlatList
            horizontal
            data={results}
            keyExtractor={(d) => String(d.unitId)}
            renderItem={({ item }) => <PropertyCardCompact data={item} />}
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={{ paddingHorizontal: 20, paddingBottom: 12, gap: 12 }}
            snapToInterval={RAIL_CARD_WIDTH + 12}
            decelerationRate="fast"
          />
        </View>
      )}
    </SafeAreaView>
  );
}
