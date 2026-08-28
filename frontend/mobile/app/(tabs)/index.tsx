import { router } from "expo-router";
import { ArrowRight, Mic, Search, Sparkles } from "lucide-react-native";
import { useMemo } from "react";
import { FlatList, ScrollView, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { POPULAR_SEARCHES, colors } from "@re/shared";

import { Touchable, refreshControl } from "../../src/components/native";
import {
  PropertyCardCompact,
  RAIL_CARD_WIDTH,
  toCardData,
  type CardData,
} from "../../src/components/property";
import { EmptyState, ErrorState } from "../../src/components/states";
import { Button, Chip, Display, Muted, Skeleton, Text } from "../../src/components/ui";
import { elevation } from "../../src/lib/platform";
import { useUnitSearch } from "../../src/hooks/queries";

function greeting(): string {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}

/** Section title + optional trailing link, sitting outside the rail's inset. */
function RailHeader({
  title,
  action,
  onAction,
}: {
  title: string;
  action?: string;
  onAction?: () => void;
}) {
  return (
    <View className="mb-3 flex-row items-center justify-between px-5">
      <Text className="font-semibold text-lg text-ink-900">{title}</Text>
      {action && (
        <Touchable
          onPress={onAction}
          feedback="tap"
          borderless
          hitSlopFrom={30}
          accessibilityLabel={`${action} ${title}`}
        >
          <Text className="font-semibold text-sm text-brand-700">{action}</Text>
        </Touchable>
      )}
    </View>
  );
}

/**
 * Horizontal rail. Snapping to card width gives the flick a detent so cards
 * always come to rest aligned — the thing that separates a native carousel
 * from a div that happens to scroll sideways.
 */
function Rail({ items }: { items: CardData[] }) {
  return (
    <FlatList
      horizontal
      data={items}
      keyExtractor={(i) => String(i.unitId)}
      renderItem={({ item }) => <PropertyCardCompact data={item} />}
      showsHorizontalScrollIndicator={false}
      contentContainerStyle={{ paddingHorizontal: 20, gap: 12 }}
      snapToInterval={RAIL_CARD_WIDTH + 12}
      decelerationRate="fast"
      snapToAlignment="start"
    />
  );
}

function RailSkeleton() {
  return (
    <View className="flex-row gap-3 px-5">
      {[0, 1].map((i) => (
        <View
          key={i}
          style={{ width: RAIL_CARD_WIDTH }}
          className="overflow-hidden rounded-lg border border-surface-200 bg-surface-0"
        >
          <Skeleton className="h-[140px] w-full rounded-none" />
          <View className="gap-2 p-3.5">
            <Skeleton className="h-3.5 w-2/3" />
            <Skeleton className="h-3 w-1/2" />
          </View>
        </View>
      ))}
    </View>
  );
}

export default function HomeScreen() {
  const recommended = useUnitSearch(useMemo(() => ({ sort: "newest", limit: 8 }), []));
  const with3d = useUnitSearch(useMemo(() => ({ has_3d: true, limit: 8 }), []));

  const recItems = (recommended.data?.items ?? []).map(toCardData);
  const threeDItems = (with3d.data?.items ?? []).map(toCardData);
  const refreshing = recommended.isRefetching || with3d.isRefetching;

  return (
    <SafeAreaView edges={["top"]} className="flex-1 bg-surface-50">
      <ScrollView
        showsVerticalScrollIndicator={false}
        contentContainerStyle={{ paddingBottom: 32 }}
        refreshControl={refreshControl(refreshing, () => {
          void recommended.refetch();
          void with3d.refetch();
        })}
      >
        {/* Greeting */}
        <View className="px-5 pb-4 pt-2">
          <Muted>{greeting()}</Muted>
          <Display className="mt-1">Find your next home</Display>
        </View>

        {/* Tap-to-search field. A real input here would summon the keyboard on
            a screen the user is only browsing — this hands off to Explore. */}
        <View className="px-5">
          <Touchable
            onPress={() => router.push("/explore")}
            feedback="tap"
            accessibilityLabel="Search properties"
            style={{
              flexDirection: "row",
              alignItems: "center",
              gap: 10,
              height: 50,
              paddingHorizontal: 16,
              borderRadius: 999,
              backgroundColor: colors.surface[0],
              borderWidth: 1,
              borderColor: colors.surface[200],
              ...elevation(1),
            }}
          >
            <Search size={19} color={colors.ink[400]} strokeWidth={2} />
            <Text className="text-base text-ink-400">Area, project or unit…</Text>
          </Touchable>
        </View>

        {/* AI hero */}
        <View className="px-5 pt-5">
          <View
            className="overflow-hidden rounded-xl bg-ink-900 p-5"
            style={{
              shadowColor: colors.ai[600],
              shadowOpacity: 0.3,
              shadowRadius: 28,
              shadowOffset: { width: 0, height: 12 },
              elevation: 8,
            }}
          >
            <View
              pointerEvents="none"
              className="absolute -right-12 -top-14 h-40 w-40 rounded-pill bg-ai-600/20"
              style={{ zIndex: 0 }}
            />
            <View style={{ zIndex: 1 }}>
              <View className="flex-row items-center gap-2">
                <View className="h-9 w-9 items-center justify-center rounded-pill bg-ai-600">
                  <Sparkles size={17} color="#FFFFFF" strokeWidth={2.25} />
                </View>
                <Text className="font-semibold text-lg text-white">AI Property Assistant</Text>
              </View>
              <Text className="mt-3 text-sm leading-6 text-surface-200">
                Describe what you need in Arabic or English — budget, area, bedrooms — and
                I&apos;ll search real developer inventory for you.
              </Text>
              <View className="mt-5 flex-row gap-2.5">
                <Button
                  label="Start voice"
                  variant="ai"
                  icon={Mic}
                  className="flex-1"
                  haptic="press"
                  onPress={() => router.push("/voice")}
                />
                <Button
                  label="Type instead"
                  variant="onDark"
                  className="flex-1"
                  onPress={() => router.push("/ai")}
                />
              </View>
            </View>
          </View>
        </View>

        {/* Popular searches — horizontal so it never eats vertical space */}
        <View className="pt-7">
          <RailHeader title="Popular searches" />
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={{ paddingHorizontal: 20, gap: 8 }}
          >
            {POPULAR_SEARCHES.map((s) => (
              <Chip
                key={s}
                label={s}
                onPress={() => router.push({ pathname: "/ai", params: { q: s } })}
              />
            ))}
          </ScrollView>
        </View>

        {/* Recommended rail */}
        <View className="pt-7">
          <RailHeader
            title="Recommended for you"
            action="See all"
            onAction={() => router.push("/explore")}
          />
          {recommended.isPending ? (
            <RailSkeleton />
          ) : recommended.isError ? (
            <View className="px-5">
              <ErrorState error={recommended.error} onRetry={() => recommended.refetch()} />
            </View>
          ) : recItems.length === 0 ? (
            <View className="px-5">
              <EmptyState
                title="No listings yet"
                subtitle="New inventory from Egyptian developers will appear here."
                action={
                  <Button
                    label="Browse all"
                    variant="secondary"
                    icon={ArrowRight}
                    fullWidth={false}
                    onPress={() => router.push("/explore")}
                  />
                }
              />
            </View>
          ) : (
            <Rail items={recItems} />
          )}
        </View>

        {/* 3D rail — only when there's something to show */}
        {threeDItems.length > 0 && (
          <View className="pt-7">
            <RailHeader
              title="Explore in 3D"
              action="See all"
              onAction={() => router.push("/explore")}
            />
            <Rail items={threeDItems} />
          </View>
        )}
      </ScrollView>
    </SafeAreaView>
  );
}
