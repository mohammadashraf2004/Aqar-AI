import { router } from "expo-router";
import { View } from "react-native";

import { useQueries } from "@tanstack/react-query";

import { PropertyCard, cardDataFromUnit } from "../../src/components/property";
import { CardSkeletonList, EmptyState, ErrorState } from "../../src/components/states";
import { Button, Heading, Screen } from "../../src/components/ui";
import { api } from "../../src/lib/api";
import { useAuth } from "../../src/lib/auth-store";
import { qk, useSavedUnits } from "../../src/hooks/queries";

export default function SavedScreen() {
  const authed = useAuth((s) => s.status === "authed");
  const saved = useSavedUnits(authed);

  const unitQueries = useQueries({
    queries: (saved.data ?? []).map((id) => ({
      queryKey: qk.unit(id),
      queryFn: () => api.catalog.unit(id),
    })),
  });

  if (!authed) {
    return (
      <Screen>
        <Heading>Saved</Heading>
        <View className="mt-6">
          <EmptyState
            title="Sign in to save properties"
            action={<Button label="Sign in" onPress={() => router.push("/(auth)/sign-in")} />}
          />
        </View>
      </Screen>
    );
  }

  return (
    <Screen>
      <Heading>Saved Units</Heading>
      <View className="mt-4">
        {saved.isPending ? (
          <CardSkeletonList count={2} />
        ) : saved.isError ? (
          <ErrorState error={saved.error} onRetry={() => saved.refetch()} />
        ) : (saved.data ?? []).length === 0 ? (
          <EmptyState title="You haven't saved any properties yet." />
        ) : (
          unitQueries.map((u) =>
            u.data ? <PropertyCard key={u.data.id} data={cardDataFromUnit(u.data)} /> : null,
          )
        )}
      </View>
    </Screen>
  );
}
