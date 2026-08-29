import { LinearGradient } from "expo-linear-gradient";
import { router } from "expo-router";
import { ArrowRight, Mic, Search, Sparkles } from "lucide-react-native";
import { useMemo } from "react";
import { FlatList, ScrollView, Text as RNText, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { POPULAR_SEARCHES, colors } from "@re/shared";

import { Touchable, refreshControl } from "../../src/components/native";
import {
  PropertyCardCompact,
  RAIL_CARD_WIDTH,
  toCardData,
  type CardData,
} from "../../src/components/property";
import { EmptyState, ErrorState } from "../../src/components/states";
import {
  Button,
  Chip,
  GradientPanel,
  Skeleton,
  Text,
} from "../../src/components/ui";
import { elevation } from "../../src/lib/platform";
import { MASTHEAD_RADIUS, gradient } from "../../src/lib/theme";
import { useUnitSearch } from "../../src/hooks/queries";

function greeting(): string {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}

/**
 * Home opens on colour, every other tab opens on white.
 *
 * The masthead runs under the status bar and the search field straddles its
 * lower edge, so the first thing on screen is the brand and the one action
 * that starts everything. It is the only full-bleed gradient in the app —
 * that is what makes arriving here feel like arriving somewhere.
 */
function Masthead() {
  const insets = useSafeAreaInsets();
  return (
    <LinearGradient
      colors={gradient.brandDeep}
      start={{ x: 0, y: 0 }}
      end={{ x: 1, y: 1 }}
      style={{
        paddingTop: insets.top + 12,
        paddingBottom: 42,
        paddingHorizontal: 20,
        borderBottomLeftRadius: MASTHEAD_RADIUS,
        borderBottomRightRadius: MASTHEAD_RADIUS,
      }}
    >
      <RNText className="font-sans text-sm text-brand-200">{greeting()}</RNText>
      <RNText className="mt-1 font-bold text-4xl tracking-tight text-white">
        Find your next home
      </RNText>
      <RNText className="mt-2 font-sans text-sm leading-5 text-brand-100">
        Live inventory from Egyptian developers, priced in EGP.
      </RNText>
    </LinearGradient>
  );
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
    <View className="flex-1 bg-surface-50">
      <ScrollView
        showsVerticalScrollIndicator={false}
        contentContainerStyle={{ paddingBottom: 28 }}
        refreshControl={refreshControl(refreshing, () => {
          void recommended.refetch();
          void with3d.refetch();
        })}
      >
        <Masthead />

        {/* Tap-to-search field, straddling the masthead edge. A real input here
            would summon the keyboard on a screen the user is only browsing —
            this hands off to Explore instead. */}
        <View className="px-5" style={{ marginTop: -26 }}>
          {/* The lift lives on this plain View, not on the Touchable inside
              it. An elevated Pressable on Android composites its ripple layer
              over its own background — the field came out 4% grey instead of
              white, under a square shadow that ignored the pill radius. Same
              split the Button uses: one view carries the elevation, another
              carries the press. */}
          <View
            style={{
              borderRadius: 999,
              backgroundColor: colors.surface[0],
              ...elevation(2),
            }}
          >
            <Touchable
              onPress={() => router.push("/explore")}
              feedback="tap"
              accessibilityLabel="Search properties"
              style={{
                flexDirection: "row",
                alignItems: "center",
                gap: 10,
                height: 52,
                paddingHorizontal: 18,
                borderRadius: 999,
                overflow: "hidden",
              }}
            >
              <Search size={19} color={colors.brand[600]} strokeWidth={2.25} />
              <Text className="text-base text-ink-400">Area, project or unit…</Text>
            </Touchable>
          </View>
        </View>

        {/* AI pitch. Kept dark rather than violet: the masthead above is
            already saturated, and a second gradient block would fight it.
            Violet stays on the badge and the voice button, where it means
            something. */}
        <View className="px-5 pt-6">
          <GradientPanel ramp="ink" className="p-5">
            <View
              pointerEvents="none"
              className="absolute -right-12 -top-14 h-40 w-40 rounded-pill bg-ai-600/25"
            />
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
          </GradientPanel>
        </View>

        {/* Popular searches — horizontal so it never eats vertical space */}
        <View className="pt-7">
          <RailHeader title="Popular searches" />
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={{ paddingHorizontal: 20, gap: 8, paddingVertical: 2 }}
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
    </View>
  );
}
