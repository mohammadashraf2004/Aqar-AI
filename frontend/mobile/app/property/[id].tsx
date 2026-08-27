import { useLocalSearchParams } from "expo-router";
import { useState } from "react";
import { Dimensions, Image, ScrollView, View } from "react-native";

import { formatArea, formatDate, formatEgp, labelize } from "@re/shared";

import { PaymentPlanCard } from "../../src/components/PaymentPlanCard";
import { AvailabilityBadge } from "../../src/components/property";
import { ErrorState } from "../../src/components/states";
import { Button, Card, Heading, Muted, Screen, Skeleton, Text } from "../../src/components/ui";
import { useAuth } from "../../src/lib/auth-store";
import { useRequestViewing, useToggleSave, useUnit } from "../../src/hooks/queries";

const W = Dimensions.get("window").width;

export default function PropertyDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const unitId = Number(id);
  const q = useUnit(unitId);
  const authed = useAuth((s) => s.status === "authed");
  const toggleSave = useToggleSave();
  const viewing = useRequestViewing();
  const [saved, setSaved] = useState(false);
  const [viewingSent, setViewingSent] = useState(false);

  if (q.isPending) {
    return (
      <Screen>
        <Skeleton className="h-56 w-full" />
        <Skeleton className="mt-4 h-6 w-1/2" />
        <Skeleton className="mt-2 h-4 w-3/4" />
      </Screen>
    );
  }
  if (q.isError || !q.data) return <Screen><ErrorState error={q.error} onRetry={() => q.refetch()} /></Screen>;

  const u = q.data;
  const viz = u.visualization;

  return (
    <Screen>
      {u.image_urls.length > 0 ? (
        <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} className="-mx-4">
          {u.image_urls.map((url) => (
            <Image key={url} source={{ uri: url }} style={{ width: W, height: 224 }} resizeMode="cover" />
          ))}
        </ScrollView>
      ) : (
        <View className="-mx-4 h-56 items-center justify-center bg-surface-200">
          <Muted>No images</Muted>
        </View>
      )}

      <View className="mt-4 flex-row items-center justify-between">
        <Heading>{u.unit_number}</Heading>
        <Text className="text-xl font-bold text-ink-900">{formatEgp(u.price_piastres)}</Text>
      </View>
      <Muted className="mt-1">
        {labelize(u.property_type)}
        {u.bedrooms != null ? ` · ${u.bedrooms} BR` : ""}
        {u.bathrooms != null ? ` · ${u.bathrooms} BA` : ""} · {formatArea(u.area)}
      </Muted>
      <View className="mt-2">
        <AvailabilityBadge unit={{ status: u.status }} />
      </View>

      <Card className="mt-4 gap-1.5">
        {u.finishing && <Row k="Finishing" v={labelize(u.finishing)} />}
        {u.view && <Row k="View" v={u.view} />}
        {u.floor != null && <Row k="Floor" v={String(u.floor)} />}
        {u.delivery_date && <Row k="Delivery" v={formatDate(u.delivery_date)} />}
        {u.availability_verified_at && (
          <Row k="Availability verified" v={formatDate(u.availability_verified_at)} />
        )}
      </Card>

      {u.payment_plans.length > 0 && (
        <View className="mt-4 gap-3">
          <Text className="text-sm font-semibold text-ink-500">Payment plans</Text>
          {u.payment_plans.map((p) => (
            <PaymentPlanCard key={p.id} plan={p} unitPricePiastres={u.price_piastres} />
          ))}
        </View>
      )}

      <Card className="mt-4 gap-2">
        <Text className="font-semibold text-ink-900">Visualization</Text>
        {viz?.has_3d ? (
          <Button label="Explore 3D" variant="ai" onPress={() => { /* opens Unit3DViewer (phase 9) */ }} />
        ) : (
          <Muted>3D visualization unavailable</Muted>
        )}
        {viz?.floor_plan_url && <Button label="View Floor Plan" variant="secondary" />}
        {viz?.virtual_tour_url && <Button label="Virtual Tour" variant="secondary" />}
      </Card>

      <View className="mt-5 gap-2">
        {authed && (
          <Button
            label={saved ? "Saved" : "Save"}
            variant="secondary"
            loading={toggleSave.isPending}
            onPress={() =>
              toggleSave.mutate(
                { unitId, saved },
                { onSuccess: () => setSaved((v) => !v) },
              )
            }
          />
        )}
        <Button
          label={viewingSent ? "Viewing requested ✓" : "Request Viewing"}
          loading={viewing.isPending}
          disabled={viewingSent}
          onPress={() =>
            viewing.mutate(
              { unit_id: unitId, preferred_slots: [] },
              { onSuccess: () => setViewingSent(true) },
            )
          }
        />
      </View>
    </Screen>
  );
}

function Row({ k, v }: { k: string; v: string }) {
  return (
    <View className="flex-row justify-between">
      <Muted>{k}</Muted>
      <Text className="text-ink-800">{v}</Text>
    </View>
  );
}
