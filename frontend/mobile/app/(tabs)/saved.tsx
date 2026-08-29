import { FlashList } from "@shopify/flash-list";
import { useQueries } from "@tanstack/react-query";
import { router } from "expo-router";
import { Heart, LogIn } from "lucide-react-native";
import { View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { refreshControl } from "../../src/components/native";
import { PropertyCard, cardDataFromUnit, type CardData } from "../../src/components/property";
import { CardSkeletonList, EmptyState, ErrorState } from "../../src/components/states";
import { Badge, Button, Display, Muted } from "../../src/components/ui";
import { api } from "../../src/lib/api";
import { haptic } from "../../src/lib/haptics";
import { useAuth } from "../../src/lib/auth-store";
import { qk, useSavedUnits, useToggleSave } from "../../src/hooks/queries";

export default function SavedScreen() {
  const authed = useAuth((s) => s.status === "authed");
  const saved = useSavedUnits(authed);
  const toggleSave = useToggleSave();

  const unitQueries = useQueries({
    queries: (saved.data ?? []).map((id) => ({
      queryKey: qk.unit(id),
      queryFn: () => api.catalog.unit(id),
    })),
  });

  if (!authed) {
    return (
      <SafeAreaView edges={["top"]} className="flex-1 bg-surface-50 px-5">
        <Display className="py-4">Saved</Display>
        <EmptyState
          icon={LogIn}
          title="Sign in to save properties"
          subtitle="Keep a shortlist of the units you like and compare them side by side."
          action={
            <Button
              label="Sign in"
              fullWidth={false}
              onPress={() => router.push("/(auth)/sign-in")}
            />
          }
        />
      </SafeAreaView>
    );
  }

  const items: CardData[] = unitQueries
    .map((u) => (u.data ? cardDataFromUnit(u.data) : null))
    .filter(Boolean) as CardData[];
  const count = (saved.data ?? []).length;

  return (
    <SafeAreaView edges={["top"]} className="flex-1 bg-surface-50">
      <View className="px-5 pb-3 pt-2">
        <View className="flex-row items-center gap-2.5">
          <Display>Saved</Display>
          {count > 0 && <Badge tone="brand">{count}</Badge>}
        </View>
        {count > 0 && <Muted className="mt-1">Tap the heart on a card to remove it.</Muted>}
      </View>

      {saved.isPending ? (
        <View className="px-5 pt-2">
          <CardSkeletonList count={2} />
        </View>
      ) : saved.isError ? (
        <View className="px-5 pt-2">
          <ErrorState error={saved.error} onRetry={() => saved.refetch()} />
        </View>
      ) : count === 0 ? (
        <View className="px-5 pt-2">
          <EmptyState
            icon={Heart}
            title="No saved properties yet"
            subtitle="Tap the heart on any property to keep it here."
            action={
              <Button
                label="Explore properties"
                variant="secondary"
                fullWidth={false}
                onPress={() => router.push("/explore")}
              />
            }
          />
        </View>
      ) : (
        <FlashList
          data={items}
          keyExtractor={(i) => String(i.unitId)}
          renderItem={({ item }) => (
            // The heart un-saves in place — no drill-in required.
            <PropertyCard
              data={item}
              saved
              onToggleSave={() =>
                toggleSave.mutate(
                  { unitId: item.unitId, saved: true },
                  {
                    onSuccess: () => {
                      haptic.success();
                      void saved.refetch();
                    },
                  },
                )
              }
            />
          )}
          ItemSeparatorComponent={() => <View className="h-4" />}
          contentContainerStyle={{ paddingHorizontal: 20, paddingTop: 8, paddingBottom: 28 }}
          showsVerticalScrollIndicator={false}
          refreshControl={refreshControl(saved.isRefetching, () => saved.refetch())}
        />
      )}
    </SafeAreaView>
  );
}
