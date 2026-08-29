import { Image } from "expo-image";
import { LinearGradient } from "expo-linear-gradient";
import { router, useLocalSearchParams } from "expo-router";
import * as WebBrowser from "expo-web-browser";
import {
  Bath,
  BedDouble,
  Box,
  Building2,
  CalendarDays,
  ChevronLeft,
  Heart,
  Layers,
  Paintbrush,
  Ruler,
  Share2,
  ShieldCheck,
  View as ViewIcon,
  X,
} from "lucide-react-native";
import { useRef, useState } from "react";
import {
  Animated,
  Dimensions,
  Modal,
  Share,
  View,
} from "react-native";
import { SafeAreaView, useSafeAreaInsets } from "react-native-safe-area-context";

import { colors, formatArea, formatDate, formatEgp, labelize, radius } from "@re/shared";

import { ListGroup, ListRow, Touchable } from "../../src/components/native";
import { PaymentPlanCard } from "../../src/components/PaymentPlanCard";
import { AvailabilityBadge } from "../../src/components/property";
import { ErrorState } from "../../src/components/states";
import {
  Badge,
  Button,
  Card,
  Display,
  Eyebrow,
  GradientPanel,
  Muted,
  Skeleton,
  Stack,
  Subheading,
  Text,
} from "../../src/components/ui";
import { Unit3DViewer } from "../../src/components/Unit3DViewer";
import { mediaUrl } from "../../src/lib/env";
import { haptic } from "../../src/lib/haptics";
import { gradient } from "../../src/lib/theme";
import { elevation } from "../../src/lib/platform";
import { useAuth } from "../../src/lib/auth-store";
import { useRequestViewing, useToggleSave, useUnit } from "../../src/hooks/queries";

const W = Dimensions.get("window").width;
const HERO_H = 340;
const BLUR = "|rF?hV%2WCj[ayj[a|j[az_NaeWBj@ayfRayfQfQfQIU%2";

/** Circular control that floats over the photo — needs its own contrast. */
function FloatingButton({
  icon: Icon,
  onPress,
  label,
  filled = false,
}: {
  icon: typeof ChevronLeft;
  onPress: () => void;
  label: string;
  filled?: boolean;
}) {
  return (
    <Touchable
      onPress={onPress}
      feedback="tap"
      borderless
      accessibilityLabel={label}
      style={{
        height: 40,
        width: 40,
        borderRadius: 999,
        alignItems: "center",
        justifyContent: "center",
        backgroundColor: "rgba(11,18,32,0.55)",
      }}
    >
      <Icon size={20} color="#FFFFFF" strokeWidth={2} fill={filled ? "#FFFFFF" : "transparent"} />
    </Touchable>
  );
}

export default function PropertyDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const unitId = Number(id);
  const q = useUnit(unitId);
  const insets = useSafeAreaInsets();
  const authed = useAuth((s) => s.status === "authed");
  const toggleSave = useToggleSave();
  const viewing = useRequestViewing();
  const [saved, setSaved] = useState(false);
  const [viewingSent, setViewingSent] = useState(false);
  const [show3d, setShow3d] = useState(false);
  const [page, setPage] = useState(0);

  // Parallax: the hero drifts at half scroll speed and zooms on over-pull —
  // the standard native detail-screen gesture.
  const scrollY = useRef(new Animated.Value(0)).current;
  const heroTransform = {
    transform: [
      {
        translateY: scrollY.interpolate({
          inputRange: [-HERO_H, 0, HERO_H],
          outputRange: [-HERO_H / 2, 0, HERO_H * 0.4],
        }),
      },
      {
        scale: scrollY.interpolate({
          inputRange: [-HERO_H, 0],
          outputRange: [2, 1],
          extrapolateRight: "clamp",
        }),
      },
    ],
  };

  if (q.isPending) {
    return (
      <View className="flex-1 bg-surface-50">
        <Skeleton className="h-[340px] w-full rounded-none" />
        <View className="gap-3 p-5">
          <Skeleton className="h-8 w-1/2" />
          <Skeleton className="h-4 w-3/4" />
          <Skeleton className="h-32 w-full" />
        </View>
      </View>
    );
  }
  if (q.isError || !q.data) {
    return (
      <SafeAreaView edges={["top"]} className="flex-1 bg-surface-50 p-5">
        <ErrorState error={q.error} onRetry={() => q.refetch()} />
      </SafeAreaView>
    );
  }

  const u = q.data;
  const viz = u.visualization;

  const specs = [
    u.bedrooms != null && { icon: BedDouble, label: "Bedrooms", value: String(u.bedrooms) },
    u.bathrooms != null && { icon: Bath, label: "Bathrooms", value: String(u.bathrooms) },
    { icon: Ruler, label: "Area", value: formatArea(u.area) },
    u.floor != null && { icon: Layers, label: "Floor", value: String(u.floor) },
  ].filter(Boolean) as { icon: typeof BedDouble; label: string; value: string }[];

  const details = [
    u.finishing && { icon: Paintbrush, label: "Finishing", value: labelize(u.finishing) },
    u.view && { icon: ViewIcon, label: "View", value: u.view },
    u.delivery_date && { icon: CalendarDays, label: "Delivery", value: formatDate(u.delivery_date) },
    u.availability_verified_at && {
      icon: ShieldCheck,
      label: "Availability verified",
      value: formatDate(u.availability_verified_at),
    },
  ].filter(Boolean) as { icon: typeof BedDouble; label: string; value: string }[];

  return (
    <View className="flex-1 bg-surface-50">
      <Animated.ScrollView
        showsVerticalScrollIndicator={false}
        scrollEventThrottle={16}
        onScroll={Animated.event([{ nativeEvent: { contentOffset: { y: scrollY } } }], {
          useNativeDriver: true,
        })}
        contentContainerStyle={{ paddingBottom: 130 }}
      >
        {/* ── Parallax hero ── */}
        <Animated.View style={[{ height: HERO_H }, heroTransform]} className="bg-surface-100">
          {u.image_urls.length > 0 ? (
            <Animated.ScrollView
              horizontal
              pagingEnabled
              showsHorizontalScrollIndicator={false}
              onMomentumScrollEnd={(e) => {
                const next = Math.round(e.nativeEvent.contentOffset.x / W);
                if (next !== page) haptic.select();
                setPage(next);
              }}
            >
              {u.image_urls.map((url) => (
                <Image
                  key={url}
                  source={{ uri: mediaUrl(url) }}
                  style={{ width: W, height: HERO_H }}
                  contentFit="cover"
                  placeholder={{ blurhash: BLUR }}
                  transition={200}
                  cachePolicy="memory-disk"
                />
              ))}
            </Animated.ScrollView>
          ) : (
            /* Same deliberate plate the cards use when a unit has no shoot
               yet — and it keeps the floating back/save controls legible,
               which they were not against a pale grey box. */
            <LinearGradient
              colors={gradient.ink}
              start={{ x: 0, y: 0 }}
              end={{ x: 1, y: 1 }}
              style={{
                height: "100%",
                width: "100%",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <Building2 size={40} color="rgba(255,255,255,0.22)" strokeWidth={1.5} />
              <Text className="mt-2 text-sm text-white/50">No photos yet</Text>
            </LinearGradient>
          )}

          {/* Scrim so the floating controls stay legible on bright photos */}
          <LinearGradient
            pointerEvents="none"
            colors={["rgba(11,18,32,0.45)", "transparent"]}
            style={{ position: "absolute", top: 0, left: 0, right: 0, height: 120 }}
          />

          {u.image_urls.length > 1 && (
            <View className="absolute bottom-5 w-full flex-row justify-center gap-1.5">
              {u.image_urls.map((url, i) => (
                <View
                  key={url}
                  className={`h-1.5 rounded-pill ${i === page ? "w-5 bg-white" : "w-1.5 bg-white/50"}`}
                />
              ))}
            </View>
          )}
        </Animated.View>

        {/* ── Body ── */}
        <View
          className="rounded-t-xl bg-surface-50 px-5 pt-6"
          style={{ marginTop: -24 }}
        >
          <Stack gap={24}>
            <View>
              <View className="mb-2 flex-row items-center gap-2">
                <AvailabilityBadge unit={{ status: u.status }} />
                {viz?.has_3d && (
                  <Badge tone="ai" icon={Box}>
                    3D tour
                  </Badge>
                )}
              </View>
              <Display>{u.unit_number}</Display>
              <Muted className="mt-1">{labelize(u.property_type)}</Muted>
              <Text className="mt-3 font-bold text-3xl text-brand-800">
                {formatEgp(u.price_piastres)}
              </Text>
            </View>

            <Card className="flex-row justify-between" elevation="sm">
              {specs.map(({ icon: Icon, label, value }) => (
                <View key={label} className="flex-1 items-center gap-1">
                  <Icon size={19} color={colors.brand[700]} strokeWidth={1.75} />
                  <Text className="font-semibold text-sm text-ink-900">{value}</Text>
                  <Muted className="text-xs">{label}</Muted>
                </View>
              ))}
            </Card>

            {/* Grouped rows — the native idiom, not a web definition list */}
            {details.length > 0 && (
              <ListGroup title="Details">
                {details.map(({ icon, label, value }, i) => (
                  <ListRow
                    key={label}
                    icon={icon}
                    label={label}
                    value={value}
                    last={i === details.length - 1}
                  />
                ))}
              </ListGroup>
            )}

            {u.payment_plans.length > 0 && (
              <View>
                <Eyebrow className="mb-2.5">Payment plans</Eyebrow>
                <Stack gap={12}>
                  {u.payment_plans.map((p) => (
                    <PaymentPlanCard key={p.id} plan={p} unitPricePiastres={u.price_piastres} />
                  ))}
                </Stack>
              </View>
            )}

            <View>
              <Eyebrow className="mb-2.5">Visualization</Eyebrow>
              {viz?.has_3d && viz.model_url ? (
                <GradientPanel ramp="ink" radius={radius.lg} className="gap-3 p-4">
                  <View className="flex-row items-center gap-2">
                    <View className="h-9 w-9 items-center justify-center rounded-pill bg-ai-600">
                      <Box size={17} color="#FFFFFF" strokeWidth={2} />
                    </View>
                    <View className="flex-1">
                      <Text className="font-semibold text-base text-white">3D model</Text>
                      <Muted className="text-xs text-ink-300">Rotate, zoom and explore</Muted>
                    </View>
                  </View>
                  <Button
                    label="Explore in 3D"
                    variant="ai"
                    haptic="press"
                    onPress={() => setShow3d(true)}
                  />
                </GradientPanel>
              ) : (
                <Card elevation="none">
                  <Muted>3D visualization unavailable for this unit.</Muted>
                </Card>
              )}

              {(viz?.floor_plan_url || viz?.virtual_tour_url) && (
                <View className="mt-2.5 gap-2.5">
                  {viz?.floor_plan_url && (
                    <Button
                      label="View floor plan"
                      variant="secondary"
                      icon={Layers}
                      onPress={() => void WebBrowser.openBrowserAsync(viz.floor_plan_url!)}
                    />
                  )}
                  {viz?.virtual_tour_url && (
                    <Button
                      label="Virtual tour"
                      variant="secondary"
                      icon={ViewIcon}
                      onPress={() => void WebBrowser.openBrowserAsync(viz.virtual_tour_url!)}
                    />
                  )}
                </View>
              )}
            </View>
          </Stack>
        </View>
      </Animated.ScrollView>

      {/* ── Floating nav over the hero — no opaque header bar stealing height ── */}
      <View
        className="absolute left-5 right-5 flex-row items-center justify-between"
        style={{ top: insets.top + 10 }}
        pointerEvents="box-none"
      >
        <FloatingButton icon={ChevronLeft} label="Go back" onPress={() => router.back()} />
        <View className="flex-row gap-2">
          <FloatingButton
            icon={Share2}
            label="Share property"
            onPress={() =>
              void Share.share({
                message: `${u.unit_number} — ${formatEgp(u.price_piastres)}`,
              })
            }
          />
          {authed && (
            <FloatingButton
              icon={Heart}
              label={saved ? "Remove from saved" : "Save property"}
              filled={saved}
              onPress={() =>
                toggleSave.mutate({ unitId, saved }, { onSuccess: () => setSaved((v) => !v) })
              }
            />
          )}
        </View>
      </View>

      {/* ── Sticky action bar, lifted clear of the home indicator ── */}
      <View
        className="absolute bottom-0 w-full border-t border-surface-200 bg-surface-0"
        style={{ paddingBottom: insets.bottom + 10, ...elevation(2) }}
      >
        <View className="flex-row items-center gap-3 px-5 pt-3">
          <View className="flex-1">
            <Muted className="text-xs">Total price</Muted>
            <Text className="font-bold text-lg text-ink-900">
              {formatEgp(u.price_piastres)}
            </Text>
          </View>
          <Button
            label={viewingSent ? "Requested" : "Request viewing"}
            className="flex-[1.4]"
            icon={viewingSent ? ShieldCheck : CalendarDays}
            loading={viewing.isPending}
            disabled={viewingSent}
            haptic="press"
            onPress={() =>
              viewing.mutate(
                { unit_id: unitId, preferred_slots: [] },
                {
                  onSuccess: () => {
                    haptic.success();
                    setViewingSent(true);
                  },
                  onError: () => haptic.error(),
                },
              )
            }
          />
        </View>
      </View>

      {/* ── 3D — mounted only on demand (spec §19, §34) ── */}
      <Modal
        visible={show3d}
        animationType="slide"
        onRequestClose={() => setShow3d(false)}
        presentationStyle="fullScreen"
      >
        <View className="flex-1 bg-ink-900">
          <SafeAreaView edges={["top"]} className="flex-row items-center justify-between px-5 py-2">
            <View>
              <Subheading className="text-white">{u.unit_number}</Subheading>
              <Muted className="text-xs text-ink-300">Drag to rotate · pinch to zoom</Muted>
            </View>
            <FloatingButton icon={X} label="Close 3D view" onPress={() => setShow3d(false)} />
          </SafeAreaView>
          {show3d && viz?.model_url ? <Unit3DViewer url={viz.model_url} /> : null}
        </View>
      </Modal>
    </View>
  );
}
