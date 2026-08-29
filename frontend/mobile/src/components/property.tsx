import { useQueryClient } from "@tanstack/react-query";
import { Image } from "expo-image";
import { LinearGradient } from "expo-linear-gradient";
import { router } from "expo-router";
import { BedDouble, Box, Building2, Check, Heart, Ruler, Sparkles } from "lucide-react-native";
import { type ReactNode } from "react";
import { View } from "react-native";

import {
  type UnitOut,
  type UnitRecommendation,
  type UnitSearchItem,
  colors,
  formatArea,
  formatEgp,
  matchPercent,
} from "@re/shared";

import { api } from "../lib/api";
import { qk } from "../hooks/queries";
import { mediaUrl } from "../lib/env";
import { elevation } from "../lib/platform";
import { gradient, photoScrim } from "../lib/theme";
import { Touchable } from "./native";
import { Badge, Text } from "./ui";

/** Tiny blurhash-ish placeholder so images fade in instead of popping. */
const BLUR = "|rF?hV%2WCj[ayj[a|j[az_NaeWBj@ayfRayfQfQfQIU%2";

/* ── Availability ────────────────────────────────────────────────────────── */

const STATUS: Record<
  string,
  { text: string; tone: "success" | "warning" | "neutral" | "danger" }
> = {
  available: { text: "Available", tone: "success" },
  reserved: { text: "Reserved", tone: "warning" },
  sold: { text: "Sold", tone: "neutral" },
  unavailable: { text: "Unavailable", tone: "danger" },
  hidden: { text: "Hidden", tone: "neutral" },
};

export function AvailabilityBadge({ unit }: { unit: { status: string; label?: string } }) {
  const s = STATUS[unit.status] ?? STATUS.unavailable!;
  return <Badge tone={s.tone}>{unit.label ?? s.text}</Badge>;
}

export function MatchScore({ score }: { score: number }) {
  return (
    <View className="flex-row items-center gap-1 self-start rounded-pill bg-ai-600 px-2.5 py-1">
      <Sparkles size={11} color="#FFFFFF" strokeWidth={2.5} />
      <Text className="font-semibold text-xs text-white">{matchPercent(score)}% Match</Text>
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
  return (
    <Text className={`font-bold text-lg text-ink-900 ${className ?? ""}`}>
      {formatEgp(pricePiastres, { locale })}
    </Text>
  );
}

/* ── Card data ───────────────────────────────────────────────────────────── */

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

/* ── Shared bits ─────────────────────────────────────────────────────────── */

function Spec({ icon: Icon, children }: { icon: typeof BedDouble; children: ReactNode }) {
  return (
    <View className="flex-row items-center gap-1.5">
      <Icon size={14} color={colors.ink[400]} strokeWidth={2} />
      <Text className="text-sm text-ink-600">{children}</Text>
    </View>
  );
}

function Media({ data, height }: { data: CardData; height: number }) {
  const uri = mediaUrl(data.imageUrl);
  return (
    <View style={{ height }} className="bg-surface-100">
      {uri ? (
        <Image
          source={{ uri }}
          style={{ width: "100%", height: "100%" }}
          contentFit="cover"
          placeholder={{ blurhash: BLUR }}
          transition={220}
          cachePolicy="memory-disk"
          accessible={false}
        />
      ) : (
        /* No photo is a real state, not an error — most of a developer's
           inventory is listed before the shoot. A flat grey box with a pin in
           it read as a broken image; a deep slate plate with the building mark
           reads as deliberate, and it gives the price scrim below something
           dark to sit on so the number stays legible either way. */
        <LinearGradient
          colors={gradient.ink}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={{ height: "100%", width: "100%", alignItems: "center", justifyContent: "center" }}
        >
          <Building2 size={34} color="rgba(255,255,255,0.22)" strokeWidth={1.5} />
        </LinearGradient>
      )}

      <View className="absolute left-3 top-3 flex-row gap-1.5">
        {data.score != null && <MatchScore score={data.score} />}
        {data.has3d && (
          <View className="flex-row items-center gap-1 self-start rounded-pill bg-accent-600 px-2.5 py-1">
            <Box size={11} color="#FFFFFF" strokeWidth={2.5} />
            <Text className="font-semibold text-xs text-white">3D</Text>
          </View>
        )}
      </View>

      {/* A scrim rather than a plate behind the price: the number is the most
          important thing on the card, and a dark chip around it makes it read
          as a sticker on the photo instead of part of it. */}
      <LinearGradient
        colors={photoScrim}
        pointerEvents="none"
        style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: "55%" }}
      />
      <View className="absolute bottom-3 left-3 right-3">
        <Text className="font-bold text-xl text-white">{formatEgp(data.pricePiastres)}</Text>
      </View>
    </View>
  );
}

function usePrefetchOpen(unitId: number) {
  const qc = useQueryClient();
  return () => {
    // warm the detail query so the next screen paints instantly (spec §76)
    void qc.prefetchQuery({
      queryKey: qk.unit(unitId),
      queryFn: () => api.catalog.unit(unitId),
    });
    router.push(`/property/${unitId}`);
  };
}

/* ── Full-width card (vertical lists) ────────────────────────────────────── */

export function PropertyCard({
  data,
  footer,
  onPress,
  onToggleSave,
  saved = false,
}: {
  data: CardData;
  footer?: ReactNode;
  onPress?: () => void;
  onToggleSave?: () => void;
  saved?: boolean;
}) {
  const open = usePrefetchOpen(data.unitId);
  return (
    <Touchable
      onPress={onPress ?? open}
      feedback="tap"
      accessibilityLabel={`${data.unitNumber}, ${data.projectName ?? "project"}, ${formatEgp(data.pricePiastres)}`}
      style={{
        borderRadius: 18,
        backgroundColor: colors.surface[0],
        overflow: "hidden",
        borderWidth: 1,
        borderColor: colors.surface[200],
        ...elevation(1),
      }}
    >
      <View>
        <Media data={data} height={176} />

        {/* Save is a first-class tap target on the card, not buried in detail */}
        {onToggleSave && (
          <Touchable
            onPress={onToggleSave}
            feedback="tap"
            borderless
            hitSlopFrom={36}
            accessibilityLabel={saved ? "Remove from saved" : "Save property"}
            accessibilityState={{ selected: saved }}
            style={{
              position: "absolute",
              right: 12,
              top: 12,
              height: 36,
              width: 36,
              borderRadius: 999,
              alignItems: "center",
              justifyContent: "center",
              backgroundColor: "rgba(11,18,32,0.55)",
            }}
          >
            <Heart
              size={18}
              color="#FFFFFF"
              strokeWidth={2}
              fill={saved ? "#FFFFFF" : "transparent"}
            />
          </Touchable>
        )}

        <View className="gap-2.5 p-4">
          <View>
            <Text className="font-semibold text-base text-ink-900">{data.unitNumber}</Text>
            <View className="mt-0.5 flex-row items-center gap-1">
              <Text className="text-sm text-ink-500">{data.projectName ?? "Project"}</Text>
              {data.city && <Text className="text-sm text-ink-400">· {data.city}</Text>}
            </View>
          </View>

          <View className="flex-row items-center gap-4">
            {data.bedrooms != null && <Spec icon={BedDouble}>{data.bedrooms} BR</Spec>}
            <Spec icon={Ruler}>{formatArea(data.areaM2)}</Spec>
          </View>

          <AvailabilityBadge unit={{ status: data.status, label: data.availabilityLabel }} />

          {data.reasons && data.reasons.length > 0 && (
            <View className="gap-1 rounded-sm bg-ai-50 p-2.5">
              {data.reasons.slice(0, 3).map((r) => (
                <View key={r} className="flex-row items-center gap-1.5">
                  <Check size={12} color={colors.ai[600]} strokeWidth={2.5} />
                  <Text className="flex-1 text-xs text-ai-700">{r}</Text>
                </View>
              ))}
            </View>
          )}

          {footer}
        </View>
      </View>
    </Touchable>
  );
}

/* ── Compact card (horizontal carousels) ─────────────────────────────────────
 * Home uses horizontal rails rather than one long vertical list — it surfaces
 * more categories per screen of thumb travel, which is the mobile trade-off.
 */

export const RAIL_CARD_WIDTH = 260;

export function PropertyCardCompact({ data }: { data: CardData }) {
  const open = usePrefetchOpen(data.unitId);
  return (
    <Touchable
      onPress={open}
      feedback="tap"
      accessibilityLabel={`${data.unitNumber}, ${formatEgp(data.pricePiastres)}`}
      style={{
        width: RAIL_CARD_WIDTH,
        borderRadius: 18,
        backgroundColor: colors.surface[0],
        overflow: "hidden",
        borderWidth: 1,
        borderColor: colors.surface[200],
        ...elevation(1),
      }}
    >
      <View>
        <Media data={data} height={140} />
        <View className="gap-1.5 p-3.5">
          <Text className="font-semibold text-sm text-ink-900" numberOfLines={1}>
            {data.unitNumber}
          </Text>
          <Text className="text-xs text-ink-500" numberOfLines={1}>
            {data.projectName ?? "Project"}
            {data.city ? ` · ${data.city}` : ""}
          </Text>
          <View className="flex-row items-center gap-3">
            {data.bedrooms != null && <Spec icon={BedDouble}>{data.bedrooms}</Spec>}
            <Spec icon={Ruler}>{formatArea(data.areaM2)}</Spec>
          </View>
        </View>
      </View>
    </Touchable>
  );
}
