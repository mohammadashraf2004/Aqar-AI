import { router } from "expo-router";
import { useMemo } from "react";
import { Pressable, View } from "react-native";

import { POPULAR_SEARCHES } from "@re/shared";

import { PropertyCard, toCardData } from "../../src/components/property";
import { CardSkeletonList, ErrorState } from "../../src/components/states";
import { Button, Card, Heading, Muted, Screen, Text } from "../../src/components/ui";
import { useUnitSearch } from "../../src/hooks/queries";

function greeting(): string {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}

export default function HomeScreen() {
  const recommended = useUnitSearch(useMemo(() => ({ sort: "newest", limit: 6 }), []));

  return (
    <Screen>
      <Text className="text-sm text-ink-400">{greeting()} 👋</Text>
      <Heading className="mt-1">What are you looking for?</Heading>

      <Card className="mt-4 gap-3 bg-ink-900">
        <Text className="text-lg font-semibold text-white">🎙 Talk to AI</Text>
        <Text className="text-sm text-ink-300">
          Tell me what you&apos;re looking for and I&apos;ll find the best options for you.
        </Text>
        <View className="flex-row gap-2">
          <Button label="Start voice" variant="ai" className="flex-1" onPress={() => router.push("/voice")} />
          <Button
            label="Type instead"
            variant="ghost"
            className="flex-1 border-ink-700"
            onPress={() => router.push("/ai")}
          />
        </View>
      </Card>

      <Text className="mb-2 mt-6 text-sm font-semibold text-ink-500">Popular searches</Text>
      <View className="flex-row flex-wrap gap-2">
        {POPULAR_SEARCHES.map((s) => (
          <Pressable
            key={s}
            className="rounded-full border border-surface-200 bg-surface-0 px-3 py-1.5"
            onPress={() => router.push({ pathname: "/ai", params: { q: s } })}
          >
            <Text className="text-sm text-ink-600">{s}</Text>
          </Pressable>
        ))}
      </View>

      <Text className="mb-2 mt-6 text-sm font-semibold text-ink-500">Recommended for you</Text>
      {recommended.isPending ? (
        <CardSkeletonList />
      ) : recommended.isError ? (
        <ErrorState error={recommended.error} onRetry={() => recommended.refetch()} />
      ) : (
        <>
          {recommended.data.items.length === 0 && <Muted>No listings yet.</Muted>}
          {recommended.data.items.map((item) => (
            <PropertyCard key={item.unit.id} data={toCardData(item)} />
          ))}
        </>
      )}
    </Screen>
  );
}
