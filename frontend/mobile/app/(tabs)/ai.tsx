import { useLocalSearchParams } from "expo-router";
import { useEffect, useRef, useState } from "react";
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  TextInput,
  View,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import type { ChatResponse } from "@re/shared";

import { PropertyCard } from "../../src/components/property";
import { Muted, Text } from "../../src/components/ui";
import { useChat } from "../../src/hooks/queries";
import { chatRecommendations, chatSearchUnits } from "../../src/lib/chat";
import { useConversation } from "../../src/lib/session";

interface Turn {
  role: "user" | "assistant";
  text: string;
  data?: ChatResponse;
}

const FOLLOW_UPS = ["Show me 3-bedroom options", "What fits 50k / month?", "Anything with 3D?"];

export default function AiChatScreen() {
  const params = useLocalSearchParams<{ q?: string }>();
  const sessionId = useConversation((s) => s.conversationId);
  const chat = useChat();
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const scroller = useRef<ScrollView>(null);

  function send(message: string) {
    const text = message.trim();
    if (!text || chat.isPending) return;
    setTurns((t) => [...t, { role: "user", text }]);
    setInput("");
    chat.mutate(
      { message: text, sessionId, language: /[؀-ۿ]/.test(text) ? "ar" : "en" },
      {
        onSuccess: (data) =>
          setTurns((t) => [...t, { role: "assistant", text: data.response, data }]),
        onError: () =>
          setTurns((t) => [
            ...t,
            { role: "assistant", text: "Something went wrong. Please try again." },
          ]),
      },
    );
  }

  useEffect(() => {
    if (params.q) send(params.q);
  
  }, [params.q]);

  useEffect(() => {
    scroller.current?.scrollToEnd({ animated: true });
  }, [turns, chat.isPending]);

  return (
    <SafeAreaView edges={["top"]} className="flex-1 bg-surface-50">
      <KeyboardAvoidingView
        style={{ flex: 1 }}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        <ScrollView ref={scroller} contentContainerStyle={{ padding: 16, paddingBottom: 24 }}>
          {turns.length === 0 && (
            <View className="mt-10 items-center gap-2">
              <Text className="text-lg font-semibold text-ink-800">
                Ask me anything about properties
              </Text>
              <Muted className="text-center">
                Budget, area, bedrooms, payment plan, 3D — I&apos;ll find the best options.
              </Muted>
            </View>
          )}

          {turns.map((turn, i) => (
            <View key={i} className="mb-3">
              <View
                className={`max-w-[85%] rounded-xl px-3 py-2 ${
                  turn.role === "user" ? "self-end bg-brand-600" : "self-start bg-surface-0"
                }`}
              >
                <Text className={turn.role === "user" ? "text-white" : "text-ink-800"}>
                  {turn.text}
                </Text>
              </View>

              {turn.data && <ChatResults data={turn.data} />}
            </View>
          ))}

          {chat.isPending && <Muted className="mt-1">AI is thinking…</Muted>}
        </ScrollView>

        {turns.length > 0 && !chat.isPending && (
          <View className="flex-row flex-wrap gap-2 px-4 pb-2">
            {FOLLOW_UPS.map((f) => (
              <Pressable
                key={f}
                onPress={() => send(f)}
                className="rounded-full border border-surface-200 bg-surface-0 px-3 py-1.5"
              >
                <Text className="text-xs text-ink-600">{f}</Text>
              </Pressable>
            ))}
          </View>
        )}

        <View className="flex-row items-center gap-2 border-t border-surface-200 bg-surface-0 p-3">
          <TextInput
            value={input}
            onChangeText={setInput}
            placeholder="Tell me what you're looking for…"
            className="flex-1 rounded-full bg-surface-100 px-4 py-2 text-ink-800"
            onSubmitEditing={() => send(input)}
            returnKeyType="send"
          />
          <Pressable
            onPress={() => send(input)}
            className="h-10 w-10 items-center justify-center rounded-full bg-brand-600"
          >
            <Text className="text-white">→</Text>
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

function ChatResults({ data }: { data: ChatResponse }) {
  const cards = chatRecommendations(data);
  const list = cards.length > 0 ? cards : chatSearchUnits(data);
  if (list.length === 0) return null;
  return (
    <View className="mt-2">
      {list.map((c) => (
        <PropertyCard key={c.unitId} data={c} />
      ))}
    </View>
  );
}
