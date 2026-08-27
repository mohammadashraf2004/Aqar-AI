import { useMemo, useState } from "react";
import { View } from "react-native";

import { EGYPT_LOCATIONS, UNIT_SORTS, type UnitSort } from "@re/shared";

import { PropertyCard, toCardData } from "../../src/components/property";
import { CardSkeletonList, EmptyState, ErrorState } from "../../src/components/states";
import { Chip, Heading, Muted, Screen, Text } from "../../src/components/ui";
import { useUnitSearch } from "../../src/hooks/queries";

const BEDROOMS = [1, 2, 3, 4, 5];
const PRICE_CAPS: { label: string; value?: number }[] = [
  { label: "Any" },
  { label: "≤ 6M", value: 6_000_000 },
  { label: "≤ 10M", value: 10_000_000 },
  { label: "≤ 15M", value: 15_000_000 },
];

export default function ExploreScreen() {
  const [city, setCity] = useState<string | undefined>();
  const [bedrooms, setBedrooms] = useState<number | undefined>();
  const [maxPrice, setMaxPrice] = useState<number | undefined>();
  const [has3d, setHas3d] = useState(false);
  const [sort, setSort] = useState<UnitSort>("relevance");

  const body = useMemo(
    () => ({ city, bedrooms, max_price: maxPrice, has_3d: has3d || undefined, sort, limit: 20 }),
    [city, bedrooms, maxPrice, has3d, sort],
  );
  const q = useUnitSearch(body);

  return (
    <Screen>
      <Heading>Explore</Heading>

      <Text className="mb-2 mt-4 text-xs font-semibold uppercase text-ink-400">Location</Text>
      <View className="flex-row flex-wrap gap-2">
        <Chip label="All" selected={!city} onPress={() => setCity(undefined)} />
        {EGYPT_LOCATIONS.slice(0, 6).map((l) => (
          <Chip key={l} label={l} selected={city === l} onPress={() => setCity(city === l ? undefined : l)} />
        ))}
      </View>

      <Text className="mb-2 mt-4 text-xs font-semibold uppercase text-ink-400">Bedrooms</Text>
      <View className="flex-row flex-wrap gap-2">
        {BEDROOMS.map((b) => (
          <Chip
            key={b}
            label={`${b}+`}
            selected={bedrooms === b}
            onPress={() => setBedrooms(bedrooms === b ? undefined : b)}
          />
        ))}
      </View>

      <Text className="mb-2 mt-4 text-xs font-semibold uppercase text-ink-400">Max price</Text>
      <View className="flex-row flex-wrap gap-2">
        {PRICE_CAPS.map((p) => (
          <Chip
            key={p.label}
            label={p.label}
            selected={maxPrice === p.value}
            onPress={() => setMaxPrice(p.value)}
          />
        ))}
      </View>

      <View className="mt-4 flex-row items-center gap-2">
        <Chip label="Has 3D" selected={has3d} onPress={() => setHas3d((v) => !v)} />
        <Chip
          label={`Sort: ${sort.replace("_", " ")}`}
          onPress={() => {
            const i = UNIT_SORTS.indexOf(sort);
            setSort(UNIT_SORTS[(i + 1) % UNIT_SORTS.length]!);
          }}
        />
      </View>

      <View className="mt-5">
        {q.isPending ? (
          <CardSkeletonList />
        ) : q.isError ? (
          <ErrorState error={q.error} onRetry={() => q.refetch()} />
        ) : q.data.items.length === 0 ? (
          <EmptyState title="No exact matches" subtitle="Try widening your filters." />
        ) : (
          <>
            <Muted className="mb-2">{q.data.total} results</Muted>
            {q.data.items.map((item) => (
              <PropertyCard key={item.unit.id} data={toCardData(item)} />
            ))}
          </>
        )}
      </View>
    </Screen>
  );
}
