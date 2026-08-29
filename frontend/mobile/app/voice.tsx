import { LinearGradient } from "expo-linear-gradient";
import { router } from "expo-router";
import { Mic, MicOff, PhoneOff, Sparkles, Square, X } from "lucide-react-native";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  Animated,
  Easing,
  FlatList,
  Pressable,
  ScrollView,
  StyleSheet,
  Text as RNText,
  useWindowDimensions,
  View,
  type ViewStyle,
} from "react-native";
import Svg, { Defs, RadialGradient, Rect, Stop } from "react-native-svg";

import { colors } from "@re/shared";

import { Touchable } from "../src/components/native";
import {
  PropertyCardCompact,
  RAIL_CARD_WIDTH,
  type CardData,
} from "../src/components/property";
import { api } from "../src/lib/api";
import { useAuth } from "../src/lib/auth-store";
import { voiceToolCards } from "../src/lib/chat";
import { haptic } from "../src/lib/haptics";
import { useSafeInsets } from "../src/lib/safe-area";
import { useConversation } from "../src/lib/session";
import { gradient } from "../src/lib/theme";
import { createVoiceSession, type VoiceSession, type VoiceState } from "../src/lib/voice-session";

type Line = { role: "user" | "assistant"; text: string };

/**
 * Voice is the one screen that goes dark.
 *
 * Everywhere else the app is white documents inside teal chrome. Here the
 * chrome *is* the screen: an ink backdrop lit by a navy bloom crossing into a
 * teal one, because navy means "this is the AI" throughout the product and
 * this is the most AI thing in it. Dark also earns its keep functionally — hands-free means the
 * user is often not looking, and when they do look it is often at night, and a
 * glowing orb on ink is legible at a glance in a way a black disc on white
 * never was.
 */

/**
 * Orb appearance per state.
 *
 * `ramp` is the fill, `ring` the halo. Colour never carries the state alone —
 * `label` says it in words and the haptics say it through touch.
 */
const ORB: Record<
  VoiceState,
  { ramp: readonly [string, string]; ring: string; label: string; hint?: string }
> = {
  // Idle wears the signature blend — navy running into the brand teal — because
  // it is the invitation, and it should look like this product.
  idle: {
    ramp: gradient.ai,
    ring: "rgba(44,95,168,0.24)",
    label: "Tap to talk",
    hint: "Ask about budget, area, bedrooms or payment plans",
  },
  connecting: {
    ramp: [colors.ink[700], colors.ink[600]],
    ring: "rgba(148,163,184,0.18)",
    label: "Connecting…",
  },
  // Whose turn it is, in colour: teal is you, navy is the assistant. They have
  // to be told apart at a glance from across a room, so the two live states get
  // the two ends of the palette rather than two shades of one.
  listening: {
    ramp: [colors.brand[600], colors.brand[400]],
    ring: "rgba(20,184,166,0.32)",
    label: "Listening",
    hint: "Speak naturally — Arabic or English",
  },
  thinking: {
    ramp: [colors.accent[700], colors.accent[500]],
    ring: "rgba(14,165,233,0.26)",
    label: "Searching inventory…",
  },
  speaking: {
    ramp: [colors.ai[700], colors.ai[500]],
    ring: "rgba(44,95,168,0.32)",
    label: "Speaking",
    hint: "Tap the orb to interrupt",
  },
  error: {
    ramp: [colors.danger[700], colors.danger[500]],
    ring: "rgba(239,68,68,0.24)",
    label: "Something went wrong",
    hint: "Tap to try again",
  },
  reconnecting: {
    ramp: [colors.warning[700], colors.warning[500]],
    ring: "rgba(245,158,11,0.24)",
    label: "Reconnecting…",
  },
};

/**
 * The orb is sized from the viewport, not pinned to a constant.
 *
 * At a fixed 148pt the block below the header reserved 222pt before a word of
 * transcript, which overflowed the short iPhones (the controls were pushed
 * under the home indicator) and left a hole on the tall ones. Clamped so it
 * never becomes a dot on a small screen or a beach ball on a tablet.
 */
const HALO_MAX = 1.5;

function orbSize(height: number): number {
  return Math.round(Math.min(156, Math.max(104, height * 0.17)));
}

/**
 * A soft radial glow.
 *
 * A plain `View` with a border radius and 25% opacity gives a *hard-edged*
 * disc — on a dark screen that reads as a stray purple circle, not as light.
 * SVG is the only way to get a real falloff here (`expo-linear-gradient` is
 * linear-only, and blurring a view costs GPU on every frame). Each instance
 * needs its own gradient `id`; two `<Defs>` sharing one would collide.
 */
function Bloom({
  id,
  color,
  size,
  style,
}: {
  id: string;
  color: string;
  size: number;
  style: ViewStyle;
}) {
  return (
    <Svg
      width={size}
      height={size}
      pointerEvents="none"
      style={[{ position: "absolute" }, style]}
    >
      <Defs>
        <RadialGradient id={id} cx="50%" cy="50%" r="50%">
          <Stop offset="0%" stopColor={color} stopOpacity={0.42} />
          <Stop offset="55%" stopColor={color} stopOpacity={0.13} />
          <Stop offset="100%" stopColor={color} stopOpacity={0} />
        </RadialGradient>
      </Defs>
      <Rect width={size} height={size} fill={`url(#${id})`} />
    </Svg>
  );
}

/** What to say when there is nothing to say yet. */
const PROMPTS = [
  "“Apartment in New Cairo under 10 million”",
  "“What can I get for 50 thousand a month?”",
  "“Show me 3-bedroom units with a 3D tour”",
];

/**
 * One expanding ring. Two of these, offset in time, read as sonar — the
 * ordinary vocabulary for "a microphone is open" — without needing a library.
 */
function Halo({
  progress,
  color,
  size,
  delayed = false,
}: {
  progress: Animated.Value;
  color: string;
  size: number;
  delayed?: boolean;
}) {
  // The second ring reads the same driver half a cycle out of phase, so one
  // animation powers both and they can never drift apart.
  const shifted = delayed
    ? Animated.modulo(Animated.add(progress, 0.5), 1)
    : progress;
  return (
    <Animated.View
      pointerEvents="none"
      style={{
        position: "absolute",
        height: size,
        width: size,
        borderRadius: 999,
        backgroundColor: color,
        transform: [
          { scale: shifted.interpolate({ inputRange: [0, 1], outputRange: [1, HALO_MAX] }) },
        ],
        opacity: shifted.interpolate({ inputRange: [0, 1], outputRange: [0.75, 0] }),
      }}
    />
  );
}

export default function VoiceScreen() {
  const { height } = useWindowDimensions();
  // Not `SafeAreaView`: this screen is a native modal, where the provider
  // measures nothing and reports zero on iOS. See `useSafeInsets`.
  const insets = useSafeInsets();
  const orb = orbSize(height);
  const authed = useAuth((s) => s.status === "authed");
  const sessionId = useConversation((s) => s.conversationId);
  const [state, setState] = useState<VoiceState>("idle");
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [muted, setMuted] = useState(false);
  const [lines, setLines] = useState<Line[]>([]);
  const [results, setResults] = useState<CardData[]>([]);
  const sessionRef = useRef<VoiceSession | null>(null);
  const scroller = useRef<ScrollView>(null);

  // `useAnimatedValue` only exists in RN 0.77+; this project is on 0.76.
  const pulse = useRef(new Animated.Value(0)).current;
  const level = useRef(new Animated.Value(0)).current;
  const live = state === "listening" || state === "speaking";
  const connected = state !== "idle" && state !== "error";

  useEffect(() => {
    api.voice
      .config()
      .then((c) => setEnabled(c.enabled))
      .catch(() => setEnabled(false));
    return () => sessionRef.current?.stop();
  }, []);

  // Sonar while the mic or speaker is live. The loop stops when inactive, so a
  // still screen costs nothing.
  useEffect(() => {
    if (!live) {
      pulse.stopAnimation();
      pulse.setValue(0);
      return;
    }
    const loop = Animated.loop(
      Animated.timing(pulse, {
        toValue: 1,
        duration: 2200,
        easing: Easing.out(Easing.quad),
        useNativeDriver: true,
      }),
    );
    loop.start();
    return () => loop.stop();
  }, [live, pulse]);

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
    setNotice(null);
    setMuted(false);
    const s = createVoiceSession(sessionId, "ar", {
      onState: setState,
      onUserText: (t) => push("user", t),
      onAssistantText: (t) => push("assistant", t),
      onToolResult: (name, result) => {
        const cards = voiceToolCards(name, result);
        if (cards.length > 0) setResults(cards);
      },
      // Driven off the audio thread's own frames, so the orb swells with the
      // actual voice. Not native-driven: the value comes from JS either way,
      // and animating it natively would only add a frame of latency.
      onLevel: (v) => level.setValue(v),
      onError: (message) => {
        setNotice(message);
        setState("error");
      },
    });
    sessionRef.current = s;
    await s.start();
  }

  function onOrbPress() {
    haptic.press();
    if (state === "idle" || state === "error") void startSession();
    else if (state === "speaking") sessionRef.current?.interrupt();
  }

  function toggleMute() {
    haptic.tap();
    setMuted((m) => {
      sessionRef.current?.setMuted(!m);
      return !m;
    });
  }

  function endSession() {
    haptic.tap();
    sessionRef.current?.stop();
    sessionRef.current = null;
    setMuted(false);
  }

  function close() {
    sessionRef.current?.stop();
    router.back();
  }

  // Loud speech should read as a bigger orb, but only just — a control that
  // jumps 40% on every syllable is noise, not feedback.
  const orbScale = level.interpolate({
    inputRange: [0, 1],
    outputRange: [1, 1.09],
    extrapolate: "clamp",
  });

  return (
    <View className="flex-1" style={{ backgroundColor: colors.ink[900] }}>
      {/* Backdrop: ink base, lit from two corners. The bloom is what keeps a
          dark screen from reading as "the app failed to load". */}
      <LinearGradient
        colors={gradient.ink}
        start={{ x: 0, y: 0 }}
        end={{ x: 1, y: 1 }}
        style={StyleSheet.absoluteFill}
      />
      <Bloom id="voiceBloomAi" color={colors.ai[500]} size={520} style={{ left: -150, top: -170 }} />
      <Bloom
        id="voiceBloomBrand"
        color={colors.brand[400]}
        size={460}
        style={{ right: -160, bottom: -150 }}
      />

      <View
        className="flex-1"
        style={{ paddingTop: insets.top, paddingBottom: Math.max(insets.bottom, 10) }}
      >
        {/* ── Header ── */}
        <View className="flex-row items-center justify-between px-5 pt-3">
          <View className="flex-row items-center gap-2.5">
            <LinearGradient
              colors={gradient.ai}
              start={{ x: 0, y: 0 }}
              end={{ x: 1, y: 1 }}
              style={{
                height: 34,
                width: 34,
                borderRadius: 999,
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <Sparkles size={16} color="#FFFFFF" strokeWidth={2.25} />
            </LinearGradient>
            <View>
              <RNText className="font-semibold text-base text-white">Voice assistant</RNText>
              <RNText className="font-sans text-xs text-ink-300">
                Searches real developer inventory
              </RNText>
            </View>
          </View>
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
              backgroundColor: "rgba(255,255,255,0.10)",
            }}
          >
            <X size={20} color="#FFFFFF" strokeWidth={2} />
          </Touchable>
        </View>

        {/* ── Orb ── */}
        <View className="items-center gap-4 px-6 pb-5 pt-6">
          <View
            style={{
              height: orb * HALO_MAX,
              width: orb * HALO_MAX,
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            {live && (
              <>
                <Halo progress={pulse} color={look.ring} size={orb} />
                <Halo progress={pulse} color={look.ring} size={orb} delayed />
              </>
            )}
            <Animated.View style={{ transform: [{ scale: orbScale }] }}>
              <Pressable
                onPress={onOrbPress}
                // Style by value only. NativeWind's interop drops a function
                // `style` outright when the element also carries a `className`,
                // and the colour here *is* the state.
                cssInterop={false}
                style={({ pressed }) => ({
                  height: orb,
                  width: orb,
                  borderRadius: 999,
                  alignItems: "center",
                  justifyContent: "center",
                  overflow: "hidden",
                  opacity: pressed ? 0.9 : 1,
                })}
                accessibilityRole="button"
                accessibilityLabel={
                  state === "speaking" ? "Interrupt the assistant" : "Start voice assistant"
                }
                accessibilityState={{ busy: state === "connecting" || state === "thinking" }}
              >
                <LinearGradient
                  colors={look.ramp}
                  start={{ x: 0, y: 0 }}
                  end={{ x: 1, y: 1 }}
                  style={StyleSheet.absoluteFill}
                />
                {state === "speaking" ? (
                  <Square
                    size={Math.round(orb * 0.24)}
                    color="#FFFFFF"
                    strokeWidth={2}
                    fill="#FFFFFF"
                  />
                ) : muted ? (
                  <MicOff size={Math.round(orb * 0.31)} color="#FFFFFF" strokeWidth={1.75} />
                ) : (
                  <Mic size={Math.round(orb * 0.31)} color="#FFFFFF" strokeWidth={1.75} />
                )}
              </Pressable>
            </Animated.View>
          </View>

          <View className="items-center gap-2">
            <RNText className="text-center font-bold text-2xl tracking-tight text-white">
              {muted && connected ? "Muted" : look.label}
            </RNText>
            {look.hint && !muted && (
              <RNText className="px-6 text-center font-sans text-sm leading-5 text-ink-300">
                {look.hint}
              </RNText>
            )}
            {muted && connected && (
              <RNText className="px-6 text-center font-sans text-sm leading-5 text-ink-300">
                The assistant can&apos;t hear you — tap Unmute to carry on.
              </RNText>
            )}
          </View>
        </View>

        {/* ── Transcript, or guidance when there isn't one yet ── */}
        <ScrollView
          ref={scroller}
          className="flex-1"
          contentContainerStyle={{ paddingHorizontal: 20, paddingBottom: 16 }}
          showsVerticalScrollIndicator={false}
        >
          {lines.length === 0 ? (
            <View className="gap-2.5 pt-1">
              {enabled === false ? (
                <View className="rounded-lg border border-warning-500/30 bg-warning-500/10 p-4">
                  <RNText className="font-semibold text-sm text-white">
                    Voice isn&apos;t configured on the server
                  </RNText>
                  <RNText className="mt-1 font-sans text-sm leading-5 text-ink-300">
                    Text chat still works — go back and use the Assistant tab.
                  </RNText>
                </View>
              ) : notice ? (
                <View className="rounded-lg border border-danger-500/30 bg-danger-500/10 p-4">
                  <RNText className="font-sans text-sm leading-5 text-white">{notice}</RNText>
                </View>
              ) : (
                <>
                  <RNText
                    className="mb-1 font-semibold text-xs uppercase text-ink-400"
                    style={{ letterSpacing: 1.2 }}
                  >
                    Try saying
                  </RNText>
                  {PROMPTS.map((p) => (
                    <View
                      key={p}
                      className="rounded-lg border border-white/10 bg-white/[0.06] px-4 py-3"
                    >
                      <RNText className="font-sans text-sm leading-5 text-ink-200">{p}</RNText>
                    </View>
                  ))}
                </>
              )}
            </View>
          ) : (
            lines.map((l, i) => (
              <View
                key={i}
                className={`mb-2 max-w-[86%] px-4 py-2.5 ${
                  l.role === "user"
                    ? "self-end rounded-lg rounded-br-xs bg-white"
                    : "self-start rounded-lg rounded-bl-xs border border-white/10 bg-white/[0.08]"
                }`}
              >
                <RNText
                  className={`font-sans text-base leading-6 ${
                    l.role === "user" ? "text-ink-900" : "text-white"
                  }`}
                >
                  {l.text}
                </RNText>
              </View>
            ))
          )}
        </ScrollView>

        {/* Results ride in a rail above the controls — the user is talking, so
            they should never have to scroll to find them. */}
        {results.length > 0 && (
          <View className="border-t border-white/10 pt-3">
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

        {/* ── Controls, in the thumb zone ──
            The orb is the focal point but it sits two-thirds up the screen;
            the actions that end or mute a live call belong under the thumb. */}
        <View className="flex-row items-center justify-center gap-3 px-5 pb-2 pt-3">
          {connected ? (
            <>
              <Touchable
                onPress={toggleMute}
                feedback="none"
                accessibilityLabel={muted ? "Unmute microphone" : "Mute microphone"}
                accessibilityState={{ selected: muted }}
                style={{
                  height: 56,
                  flex: 1,
                  flexDirection: "row",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: 8,
                  borderRadius: 999,
                  borderWidth: 1,
                  borderColor: "rgba(255,255,255,0.22)",
                  backgroundColor: muted ? "rgba(255,255,255,0.20)" : "rgba(255,255,255,0.08)",
                }}
              >
                {muted ? (
                  <MicOff size={19} color="#FFFFFF" strokeWidth={2} />
                ) : (
                  <Mic size={19} color="#FFFFFF" strokeWidth={2} />
                )}
                <RNText className="font-semibold text-base text-white">
                  {muted ? "Unmute" : "Mute"}
                </RNText>
              </Touchable>
              <Touchable
                onPress={endSession}
                feedback="none"
                accessibilityLabel="End voice session"
                style={{
                  height: 56,
                  flex: 1,
                  flexDirection: "row",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: 8,
                  borderRadius: 999,
                  backgroundColor: colors.danger[600],
                }}
              >
                <PhoneOff size={19} color="#FFFFFF" strokeWidth={2} />
                <RNText className="font-semibold text-base text-white">End</RNText>
              </Touchable>
            </>
          ) : (
            <Touchable
              onPress={onOrbPress}
              feedback="none"
              disabled={enabled === false}
              accessibilityLabel={state === "error" ? "Try again" : "Start talking"}
              style={{
                height: 56,
                flex: 1,
                flexDirection: "row",
                alignItems: "center",
                justifyContent: "center",
                gap: 8,
                borderRadius: 999,
                backgroundColor: "#FFFFFF",
              }}
            >
              <Mic size={19} color={colors.ink[900]} strokeWidth={2.25} />
              <RNText className="font-semibold text-base text-ink-900">
                {state === "error" ? "Try again" : "Start talking"}
              </RNText>
            </Touchable>
          )}
        </View>
      </View>
    </View>
  );
}
