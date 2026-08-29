import { LinearGradient } from "expo-linear-gradient";
import { router, useLocalSearchParams } from "expo-router";
import { ArrowUp, Mic, Sparkles } from "lucide-react-native";
import { useEffect, useRef, useState } from "react";
import {
  ActivityIndicator,
  FlatList,
  KeyboardAvoidingView,
  ScrollView,
  TextInput,
  View,
} from "react-native";
import { SafeAreaView, useSafeAreaInsets } from "react-native-safe-area-context";

import { type ChatResponse, colors } from "@re/shared";

import { Touchable } from "../../src/components/native";
import {
  PropertyCardCompact,
  RAIL_CARD_WIDTH,
  type CardData,
} from "../../src/components/property";
import { Chip, IconButton, Muted, Subheading, Text } from "../../src/components/ui";
import { haptic } from "../../src/lib/haptics";
import { isIOS } from "../../src/lib/platform";
import { gradient, tabBarHeight } from "../../src/lib/theme";
import { useChat } from "../../src/hooks/queries";
import { chatRecommendations, chatSearchUnits } from "../../src/lib/chat";
import { useConversation } from "../../src/lib/session";

interface Turn {
  role: "user" | "assistant";
  text: string;
  data?: ChatResponse;
}

const FOLLOW_UPS = ["Show me 3-bedroom options", "What fits 50k / month?", "Anything with 3D?"];
const STARTERS = [
  "Apartment in New Cairo under 10M",
  "3 bedrooms with a payment plan",
  "Ready to move, North Coast",
];

/** Results ride in a horizontal rail so a reply never buries the conversation. */
function ChatResults({ data }: { data: ChatResponse }) {
  const cards = chatRecommendations(data);
  const list: CardData[] = cards.length > 0 ? cards : chatSearchUnits(data);
  if (list.length === 0) return null;
  return (
    <FlatList
      horizontal
      data={list}
      keyExtractor={(c) => String(c.unitId)}
      renderItem={({ item }) => <PropertyCardCompact data={item} />}
      showsHorizontalScrollIndicator={false}
      contentContainerStyle={{ paddingVertical: 12, paddingRight: 20, gap: 12 }}
      snapToInterval={RAIL_CARD_WIDTH + 12}
      decelerationRate="fast"
      className="-mr-5"
    />
  );
}

export default function AiChatScreen() {
  const params = useLocalSearchParams<{ q?: string }>();
  const sessionId = useConversation((s) => s.conversationId);
  const insets = useSafeAreaInsets();
  const chat = useChat();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const scroller = useRef<ScrollView>(null);

  function send(message: string) {
    const text = message.trim();
    if (!text || chat.isPending) return;
    haptic.tap();
    setTurns((t) => [...t, { role: "user", text }]);
    setInput("");
    chat.mutate(
      { message: text, sessionId, language: /[؀-ۿ]/.test(text) ? "ar" : "en" },
      {
        onSuccess: (data) =>
          setTurns((t) => [...t, { role: "assistant", text: data.response, data }]),
        onError: () => {
          haptic.error();
          setTurns((t) => [
            ...t,
            { role: "assistant", text: "Something went wrong. Please try again." },
          ]);
        },
      },
    );
  }

  useEffect(() => {
    if (params.q) send(params.q);
  }, [params.q]);

  useEffect(() => {
    scroller.current?.scrollToEnd({ animated: true });
  }, [turns, chat.isPending]);

  const canSend = input.trim().length > 0 && !chat.isPending;

  return (
    <SafeAreaView edges={["top"]} className="flex-1 bg-surface-50">
      {/* Header */}
      <View className="flex-row items-center justify-between border-b border-surface-200 bg-surface-0 px-5 py-3">
        <View className="flex-row items-center gap-2.5">
          <LinearGradient
            colors={gradient.ai}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 1 }}
            style={{
              height: 36,
              width: 36,
              borderRadius: 999,
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <Sparkles size={17} color="#FFFFFF" strokeWidth={2.25} />
          </LinearGradient>
          <View>
            <Text className="font-semibold text-base text-ink-900">AI Assistant</Text>
            <Muted className="text-xs">Searches real inventory</Muted>
          </View>
        </View>
        <Touchable
          onPress={() => router.push("/voice")}
          feedback="press"
          borderless
          accessibilityLabel="Switch to voice"
          style={{
            height: 44,
            width: 44,
            borderRadius: 999,
            alignItems: "center",
            justifyContent: "center",
            backgroundColor: colors.ai[50],
          }}
        >
          <Mic size={19} color={colors.ai[600]} strokeWidth={2} />
        </Touchable>
      </View>

      {/* The composer must ride above the keyboard AND the tab bar — on iOS the
          tab bar height is the offset; Android resizes the window itself. */}
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={isIOS ? "padding" : undefined}
        keyboardVerticalOffset={isIOS ? tabBarHeight(insets.bottom) : 0}
      >
        <ScrollView
          ref={scroller}
          contentContainerStyle={{ padding: 20, paddingBottom: 28 }}
          showsVerticalScrollIndicator={false}
          keyboardDismissMode="interactive"
          keyboardShouldPersistTaps="handled"
        >
          {turns.length === 0 && (
            <View className="mt-8 items-center gap-3">
              <View className="h-16 w-16 items-center justify-center rounded-pill bg-ai-50">
                <Sparkles size={28} color={colors.ai[600]} strokeWidth={1.75} />
              </View>
              <Subheading className="text-center">Ask me anything about properties</Subheading>
              <Muted className="px-6 text-center">
                Budget, area, bedrooms, payment plans, 3D tours — in Arabic or English.
              </Muted>
              <View className="mt-3 w-full gap-2">
                {STARTERS.map((s) => (
                  <Touchable
                    key={s}
                    onPress={() => send(s)}
                    feedback="tap"
                    accessibilityLabel={s}
                    style={{
                      borderRadius: 14,
                      borderWidth: 1,
                      borderColor: colors.surface[200],
                      backgroundColor: colors.surface[0],
                      paddingHorizontal: 16,
                      paddingVertical: 14,
                    }}
                  >
                    <Text className="text-sm text-ink-700">{s}</Text>
                  </Touchable>
                ))}
              </View>
            </View>
          )}

          {turns.map((turn, i) => (
            <View key={i} className="mb-4">
              <View
                className={`max-w-[86%] px-4 py-2.5 ${
                  turn.role === "user"
                    ? "self-end rounded-lg rounded-br-xs bg-brand-700"
                    : "self-start rounded-lg rounded-bl-xs border border-surface-200 bg-surface-0"
                }`}
              >
                <Text
                  className={`text-base leading-6 ${
                    turn.role === "user" ? "text-white" : "text-ink-800"
                  }`}
                >
                  {turn.text}
                </Text>
              </View>
              {turn.data && <ChatResults data={turn.data} />}
            </View>
          ))}

          {chat.isPending && (
            <View className="flex-row items-center gap-2 self-start rounded-lg border border-surface-200 bg-surface-0 px-4 py-3">
              <ActivityIndicator size="small" color={colors.ai[600]} />
              <Muted>Searching inventory…</Muted>
            </View>
          )}
        </ScrollView>

        {turns.length > 0 && !chat.isPending && (
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={{ paddingHorizontal: 20, paddingBottom: 8, gap: 8 }}
            keyboardShouldPersistTaps="handled"
          >
            {FOLLOW_UPS.map((f) => (
              <Chip key={f} label={f} onPress={() => send(f)} />
            ))}
          </ScrollView>
        )}

        <View
          className="flex-row items-end gap-2 border-t border-surface-200 bg-surface-0 px-4 pt-3"
          style={{ paddingBottom: Math.max(insets.bottom, 12) }}
        >
          <TextInput
            value={input}
            onChangeText={setInput}
            placeholder="Tell me what you're looking for…"
            placeholderTextColor={colors.ink[400]}
            multiline
            className="max-h-28 min-h-[44px] flex-1 rounded-lg border border-surface-200 bg-surface-50 px-4 py-3 font-sans text-base text-ink-800"
            onSubmitEditing={() => send(input)}
            returnKeyType="send"
            blurOnSubmit={false}
            accessibilityLabel="Message"
          />
          <IconButton
            icon={ArrowUp}
            label="Send message"
            variant="primary"
            disabled={!canSend}
            onPress={() => send(input)}
          />
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}
