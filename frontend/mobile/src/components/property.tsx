import { router } from "expo-router";
import { type ReactNode } from "react";
import { Image, Pressable, View } from "react-native";

import {
  type UnitOut,
  type UnitRecommendation,
  type UnitSearchItem,
  formatArea,
  formatEgp,
  matchPercent,
} from "@re/shared";

import { Card, Muted, Text } from "./ui";

export function AvailabilityBadge({ unit }: { unit: { status: string; label?: string } }) {
  const map: Record<string, { text: string; cls: string }> = {
    available: { text: "Available", cls: "bg-brand-50 text-brand-700" },
    reserved: { text: "Reserved", cls: "bg-amber-50 text-amber-700" },
    sold: { text: "Sold", cls: "bg-surface-100 text-ink-400" },
    unavailable: { text: "Unavailable", cls: "bg-red-50 text-danger" },
    hidden: { text: "Hidden", cls: "bg-surface-100 text-ink-400" },
  };
  const s = map[unit.status] ?? map.unavailable!;
  return (
    <View className={`self-start rounded-full px-2 py-0.5 ${s.cls.split(" ")[0]}`}>
      <Text className={`text-xs font-semibold ${s.cls.split(" ")[1]}`}>{unit.label ?? s.text}</Text>
    </View>
  );
}

export function MatchScore({ score }: { score: number }) {
  const pct = matchPercent(score);
  return (
    <View className="self-start rounded-full bg-ai-50 px-2 py-0.5">
      <Text className="text-xs font-bold text-ai-600">{pct}% Match</Text>
    </View>
  );
}

export function PriceDisplay({
  pricePiastres,
  locale = "en-EG",
  className,
}: {
  pricePiastres: number;
  locale?: string;
  className?: string;
}) {
  return <Text className={`text-lg font-bold text-ink-900 ${className ?? ""}`}>{formatEgp(pricePiastres, { locale })}</Text>;
}

export interface CardData {
  unitId: number;
  unitNumber: string;
  projectName?: string | null;
  city?: string | null;
  pricePiastres: number;
  bedrooms?: number | null;
  areaM2: string | number;
  status: string;
  has3d: boolean;
  imageUrl?: string;
  availabilityLabel?: string;
  score?: number;
  reasons?: string[];
}

export function cardDataFromUnit(
  u: UnitOut,
  project?: { name?: string | null; city?: string | null },
): CardData {
  return {
    unitId: u.id,
    unitNumber: u.unit_number,
    projectName: project?.name ?? undefined,
    city: project?.city ?? undefined,
    pricePiastres: u.price_piastres,
    bedrooms: u.bedrooms,
    areaM2: u.area,
    status: u.status,
    has3d: Boolean(u.has_3d),
    imageUrl: u.image_urls[0],
  };
}

export function toCardData(item: UnitSearchItem | UnitRecommendation): CardData {
  const u = item.unit;
  const project = item.project;
  const isRec = "score" in item;
  return {
    unitId: u.id,
    unitNumber: u.unit_number,
    projectName: project.name,
    city: project.city,
    pricePiastres: u.price_piastres,
    bedrooms: u.bedrooms,
    areaM2: u.area,
    status: u.status,
    has3d: Boolean(u.has_3d),
    imageUrl: u.image_urls[0],
    availabilityLabel: item.availability_label,
    score: isRec ? item.score : undefined,
    reasons: isRec ? item.reasons : undefined,
  };
}

export function PropertyCard({
  data,
  footer,
  onPress,
}: {
  data: CardData;
  footer?: ReactNode;
  onPress?: () => void;
}) {
  const go = onPress ?? (() => router.push(`/property/${data.unitId}`));
  return (
    <Pressable onPress={go} accessibilityRole="button">
      <Card className="mb-3 overflow-hidden p-0">
        <View className="h-40 bg-surface-200">
          {data.imageUrl ? (
            <Image source={{ uri: data.imageUrl }} className="h-full w-full" resizeMode="cover" />
          ) : (
            <View className="h-full w-full items-center justify-center">
              <Muted>No image</Muted>
            </View>
          )}
          <View className="absolute left-2 top-2 flex-row gap-1">
            {data.score != null && <MatchScore score={data.score} />}
            {data.has3d && (
              <View className="self-start rounded-full bg-ink-900/80 px-2 py-0.5">
                <Text className="text-xs font-semibold text-white">3D</Text>
              </View>
            )}
          </View>
        </View>
        <View className="p-4">
          <Text className="text-xs text-ink-400">{data.projectName ?? "Project"}</Text>
          <View className="mt-0.5 flex-row items-center justify-between">
            <Text className="text-base font-semibold text-ink-900">{data.unitNumber}</Text>
            <PriceDisplay pricePiastres={data.pricePiastres} />
          </View>
          <Text className="mt-1 text-sm text-ink-500">
            {data.bedrooms != null ? `${data.bedrooms} BR · ` : ""}
            {formatArea(data.areaM2)}
            {data.city ? ` · ${data.city}` : ""}
          </Text>
          <View className="mt-2">
            <AvailabilityBadge unit={{ status: data.status, label: data.availabilityLabel }} />
          </View>
          {data.reasons && data.reasons.length > 0 && (
            <View className="mt-2 gap-0.5">
              {data.reasons.slice(0, 3).map((r) => (
                <Text key={r} className="text-xs text-ink-500">
                  ✓ {r}
                </Text>
              ))}
            </View>
          )}
          {footer}
        </View>
      </Card>
    </Pressable>
  );
}
