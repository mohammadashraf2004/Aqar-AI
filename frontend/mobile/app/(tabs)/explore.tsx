import { FlashList } from "@shopify/flash-list";
import { ArrowUpDown, Box, Search, SlidersHorizontal, X } from "lucide-react-native";
import { useMemo, useRef, useState } from "react";
import { ScrollView, TextInput, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { EGYPT_LOCATIONS, UNIT_SORTS, type UnitSort, colors, labelize } from "@re/shared";

import {
  Sheet,
  Touchable,
  refreshControl,
  type SheetHandle,
} from "../../src/components/native";
import { PropertyCard, toCardData } from "../../src/components/property";
import { CardSkeletonList, EmptyState, ErrorState } from "../../src/components/states";
import { Button, Chip, Eyebrow, Muted, Text } from "../../src/components/ui";
import { haptic } from "../../src/lib/haptics";
import { elevation } from "../../src/lib/platform";
import { useUnitSearch } from "../../src/hooks/queries";

const BEDROOMS = [1, 2, 3, 4, 5];
const PRICE_CAPS: { label: string; value?: number }[] = [
  { label: "Any" },
  { label: "≤ 6M", value: 6_000_000 },
  { label: "≤ 10M", value: 10_000_000 },
  { label: "≤ 15M", value: 15_000_000 },
];

interface Filters {
  city?: string;
  bedrooms?: number;
  maxPrice?: number;
  has3d: boolean;
  sort: UnitSort;
}

const EMPTY: Filters = { has3d: false, sort: "relevance" };

function FilterGroup({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <View className="mb-6">
      <Eyebrow className="mb-3">{label}</Eyebrow>
      <View className="flex-row flex-wrap gap-2">{children}</View>
    </View>
  );
}

export default function ExploreScreen() {
  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState<Filters>(EMPTY);
  // Draft state so the sheet can be cancelled without mutating the results.
  const [draft, setDraft] = useState<Filters>(EMPTY);
  const filterSheet = useRef<SheetHandle>(null);
  const sortSheet = useRef<SheetHandle>(null);

  const body = useMemo(
    () => ({
      query: query.trim() || undefined,
      city: filters.city,
      bedrooms: filters.bedrooms,
      max_price: filters.maxPrice,
      has_3d: filters.has3d || undefined,
      sort: filters.sort,
      limit: 20,
    }),
    [query, filters],
  );
  const q = useUnitSearch(body);

  const activeCount =
    (filters.city ? 1 : 0) +
    (filters.bedrooms ? 1 : 0) +
    (filters.maxPrice ? 1 : 0) +
    (filters.has3d ? 1 : 0);

  const items = (q.data?.items ?? []).map(toCardData);

  function openFilters() {
    setDraft(filters);
    filterSheet.current?.open();
  }

  return (
    <SafeAreaView edges={["top"]} className="flex-1 bg-surface-50">
      {/* ── Sticky search + filter bar. Stays put while results scroll, so the
             user can re-query without thumbing back to the top. ── */}
      <View className="bg-surface-50 pb-2">
        <View className="flex-row items-center gap-2 px-5 pb-3 pt-2">
          <View
            className="h-12 flex-1 flex-row items-center gap-2.5 rounded-pill bg-surface-0 px-4"
            style={{ borderWidth: 1, borderColor: colors.surface[200], ...elevation(1) }}
          >
            <Search size={18} color={colors.ink[400]} strokeWidth={2} />
            <TextInput
              value={query}
              onChangeText={setQuery}
              placeholder="Area, project or unit…"
              placeholderTextColor={colors.ink[400]}
              className="h-full flex-1 font-sans text-base text-ink-900"
              returnKeyType="search"
              autoCorrect={false}
              clearButtonMode="never"
              accessibilityLabel="Search properties"
            />
            {query.length > 0 && (
              <Touchable
                onPress={() => setQuery("")}
                borderless
                hitSlopFrom={30}
                accessibilityLabel="Clear search"
                feedback="select"
              >
                <X size={17} color={colors.ink[400]} strokeWidth={2.25} />
              </Touchable>
            )}
          </View>

          {/* Filter entry point — badge shows how many are active */}
          <Touchable
            onPress={openFilters}
            feedback="tap"
            accessibilityLabel={`Filters${activeCount ? `, ${activeCount} active` : ""}`}
            style={{
              height: 48,
              width: 48,
              borderRadius: 999,
              alignItems: "center",
              justifyContent: "center",
              backgroundColor: activeCount ? colors.brand[700] : colors.surface[0],
              borderWidth: 1,
              borderColor: activeCount ? colors.brand[700] : colors.surface[200],
              ...elevation(1),
            }}
          >
            <SlidersHorizontal
              size={19}
              color={activeCount ? "#FFFFFF" : colors.ink[600]}
              strokeWidth={2}
            />
            {activeCount > 0 && (
              <View className="absolute -right-0.5 -top-0.5 h-5 w-5 items-center justify-center rounded-pill border-2 border-surface-50 bg-ai-600">
                <Text className="font-bold text-[10px] text-white">{activeCount}</Text>
              </View>
            )}
          </Touchable>
        </View>

        {/* Quick filters — horizontal so they cost one row, not four */}
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={{ paddingHorizontal: 20, gap: 8 }}
          keyboardShouldPersistTaps="handled"
        >
          <Chip
            label={labelize(filters.sort)}
            icon={ArrowUpDown}
            onPress={() => sortSheet.current?.open()}
          />
          <Chip
            label="Has 3D"
            icon={Box}
            selected={filters.has3d}
            onPress={() => setFilters((f) => ({ ...f, has3d: !f.has3d }))}
          />
          {EGYPT_LOCATIONS.slice(0, 6).map((l) => (
            <Chip
              key={l}
              label={l}
              selected={filters.city === l}
              onPress={() =>
                setFilters((f) => ({ ...f, city: f.city === l ? undefined : l }))
              }
            />
          ))}
        </ScrollView>
      </View>

      {/* ── Results. FlashList recycles rows, so a long inventory stays at
             60fps instead of inflating every card up front. ── */}
      {q.isPending ? (
        <View className="px-5 pt-3">
          <CardSkeletonList count={3} />
        </View>
      ) : q.isError ? (
        <View className="px-5 pt-3">
          <ErrorState error={q.error} onRetry={() => q.refetch()} />
        </View>
      ) : items.length === 0 ? (
        <View className="px-5 pt-3">
          <EmptyState
            title="No exact matches"
            subtitle="Try widening your filters — or ask the AI assistant to find something close."
            action={
              <Button
                label="Reset filters"
                variant="secondary"
                fullWidth={false}
                onPress={() => {
                  setFilters(EMPTY);
                  setQuery("");
                }}
              />
            }
          />
        </View>
      ) : (
        <FlashList
          data={items}
          keyExtractor={(i) => String(i.unitId)}
          estimatedItemSize={320}
          renderItem={({ item }) => <PropertyCard data={item} />}
          ItemSeparatorComponent={() => <View className="h-4" />}
          contentContainerStyle={{ paddingHorizontal: 20, paddingTop: 12, paddingBottom: 28 }}
          showsVerticalScrollIndicator={false}
          keyboardDismissMode="on-drag"
          refreshControl={refreshControl(q.isRefetching, () => q.refetch())}
          ListHeaderComponent={
            <Muted className="pb-3">
              {q.data.total} {q.data.total === 1 ? "property" : "properties"}
            </Muted>
          }
        />
      )}

      {/* ── Filter sheet ── */}
      <Sheet
        ref={filterSheet}
        title="Filters"
        snapPoints={["75%"]}
        footer={
          <View className="flex-row gap-2.5">
            <Button
              label="Reset"
              variant="secondary"
              className="flex-1"
              onPress={() => setDraft(EMPTY)}
            />
            <Button
              label="Show results"
              className="flex-[2]"
              haptic="press"
              onPress={() => {
                setFilters(draft);
                filterSheet.current?.close();
              }}
            />
          </View>
        }
      >
        <FilterGroup label="Location">
          <Chip
            label="All"
            selected={!draft.city}
            onPress={() => setDraft((d) => ({ ...d, city: undefined }))}
          />
          {EGYPT_LOCATIONS.map((l) => (
            <Chip
              key={l}
              label={l}
              selected={draft.city === l}
              onPress={() => setDraft((d) => ({ ...d, city: d.city === l ? undefined : l }))}
            />
          ))}
        </FilterGroup>

        <FilterGroup label="Bedrooms">
          {BEDROOMS.map((b) => (
            <Chip
              key={b}
              label={`${b}+`}
              selected={draft.bedrooms === b}
              onPress={() =>
                setDraft((d) => ({ ...d, bedrooms: d.bedrooms === b ? undefined : b }))
              }
            />
          ))}
        </FilterGroup>

        <FilterGroup label="Max price">
          {PRICE_CAPS.map((p) => (
            <Chip
              key={p.label}
              label={p.label}
              selected={draft.maxPrice === p.value}
              onPress={() => setDraft((d) => ({ ...d, maxPrice: p.value }))}
            />
          ))}
        </FilterGroup>

        <FilterGroup label="Features">
          <Chip
            label="Has 3D tour"
            icon={Box}
            selected={draft.has3d}
            onPress={() => setDraft((d) => ({ ...d, has3d: !d.has3d }))}
          />
        </FilterGroup>
      </Sheet>

      {/* ── Sort sheet — a list of rows, not a dropdown ── */}
      <Sheet ref={sortSheet} title="Sort by" snapPoints={["55%"]}>
        {UNIT_SORTS.map((s) => {
          const active = filters.sort === s;
          return (
            <Touchable
              key={s}
              feedback="select"
              accessibilityLabel={labelize(s)}
              accessibilityState={{ selected: active }}
              onPress={() => {
                setFilters((f) => ({ ...f, sort: s }));
                haptic.tap();
                sortSheet.current?.close();
              }}
              style={{ paddingVertical: 15, borderBottomWidth: 1, borderBottomColor: colors.surface[100] }}
            >
              <Text
                className={`text-base ${active ? "font-semibold text-brand-700" : "text-ink-800"}`}
              >
                {labelize(s)}
              </Text>
            </Touchable>
          );
        })}
      </Sheet>
    </SafeAreaView>
  );
}
