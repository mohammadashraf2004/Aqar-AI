import type { BottomTabBarProps } from "@react-navigation/bottom-tabs";
import { LinearGradient } from "expo-linear-gradient";
import { Heart, Home, Search, Sparkles, User, type LucideIcon } from "lucide-react-native";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { colors } from "@re/shared";

import { haptic } from "../lib/haptics";
import { elevation } from "../lib/platform";
import { gradient, tabBarLayout } from "../lib/theme";

/**
 * The app's one piece of persistent chrome, so it carries the identity.
 *
 * It is the portal's sidebar rotated onto the bottom edge: the same filled
 * gradient capsule marks the active destination, with the icon and label
 * *inside* it, exactly as the rail does at `portal/app/(dash)/layout.tsx`.
 * Inactive destinations are glyph-only.
 *
 * That shape is also what fixes the crowding. Five permanent labels do not fit
 * across a 411dp phone — "Assistant" and "Saved" ran into each other, because
 * a long label widened its own tab and stole width from its neighbours. Only
 * one label is ever on screen now, and it sits in a capsule sized to it.
 *
 * The Assistant tab fills violet rather than teal — the same rule the rest of
 * the app follows, where violet always means "this is the AI", so the tab bar
 * teaches the colour code before you've opened anything.
 *
 * It renders in normal flow, not absolutely positioned: the navigator keeps
 * reserving its height, so no screen has to hand-pad its list to keep the last
 * row clear of the bar.
 */

interface TabConfig {
  icon: LucideIcon;
  label: string;
  ramp: readonly [string, string];
  tint: string;
}

/** Keyed by route name — the single place a tab's identity is described. */
const TABS: Record<string, TabConfig> = {
  index: { icon: Home, label: "Home", ramp: gradient.brand, tint: colors.brand[700] },
  explore: { icon: Search, label: "Explore", ramp: gradient.brand, tint: colors.brand[700] },
  ai: { icon: Sparkles, label: "Assistant", ramp: gradient.ai, tint: colors.ai[600] },
  saved: { icon: Heart, label: "Saved", ramp: gradient.brand, tint: colors.brand[700] },
  profile: { icon: User, label: "Profile", ramp: gradient.brand, tint: colors.brand[700] },
};

const CAPSULE_H = 44;

export function TabBar({ state, navigation }: BottomTabBarProps) {
  const insets = useSafeAreaInsets();

  return (
    <View
      style={{
        backgroundColor: colors.surface[50],
        paddingHorizontal: tabBarLayout.margin,
        paddingTop: tabBarLayout.gap,
        paddingBottom: Math.max(insets.bottom, tabBarLayout.minBottom),
      }}
    >
      <View
        accessibilityRole="tablist"
        style={{
          height: tabBarLayout.pill,
          flexDirection: "row",
          alignItems: "center",
          paddingHorizontal: 6,
          gap: 4,
          // A full 999 pill would curve in under the outer two tabs; xl keeps
          // the band soft without eating the first and last hit areas.
          borderRadius: 24,
          backgroundColor: colors.surface[0],
          borderWidth: 1,
          borderColor: colors.surface[200],
          ...elevation(2),
        }}
      >
        {state.routes.map((route, index) => {
          const cfg = TABS[route.name];
          if (!cfg) return null;

          const focused = state.index === index;
          const Icon = cfg.icon;

          function onPress() {
            haptic.select();
            const event = navigation.emit({
              type: "tabPress",
              target: route.key,
              canPreventDefault: true,
            });
            if (!focused && !event.defaultPrevented) navigation.navigate(route.name);
          }

          return (
            <Pressable
              key={route.key}
              onPress={onPress}
              accessibilityRole="tab"
              accessibilityState={{ selected: focused }}
              accessibilityLabel={cfg.label}
              // Opacity on both platforms here, unlike everywhere else: a
              // bounded ripple inside a rounded band clips into a square.
              //
              // `flexBasis: 0` + `minWidth: 0` is load-bearing — without it a
              // tab is at least as wide as its own content, so the widest
              // label decides everyone's width.
              cssInterop={false}
              style={({ pressed }) => ({
                flexGrow: focused ? 2.4 : 1,
                flexShrink: 1,
                flexBasis: 0,
                minWidth: 0,
                height: "100%",
                alignItems: "center",
                justifyContent: "center",
                opacity: pressed ? 0.6 : 1,
              })}
            >
              <View
                style={{
                  height: CAPSULE_H,
                  alignSelf: "stretch",
                  flexDirection: "row",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: focused ? 7 : 0,
                  paddingHorizontal: focused ? 12 : 0,
                  borderRadius: 999,
                  // Clips the gradient to the capsule — which is also why no
                  // shadow goes on this view: iOS clips a shadow on any view
                  // that clips its children. The bar's own elevation carries
                  // the depth instead.
                  overflow: "hidden",
                }}
              >
                {focused && (
                  <LinearGradient
                    colors={cfg.ramp}
                    start={{ x: 0, y: 0 }}
                    end={{ x: 1, y: 1 }}
                    style={StyleSheet.absoluteFill}
                  />
                )}
                <Icon
                  size={20}
                  color={focused ? "#FFFFFF" : colors.ink[400]}
                  strokeWidth={focused ? 2.4 : 2}
                />
                {focused && (
                  <Text
                    numberOfLines={1}
                    style={{
                      flexShrink: 1,
                      fontSize: 13,
                      fontFamily: "Rubik_600SemiBold",
                      color: "#FFFFFF",
                    }}
                  >
                    {cfg.label}
                  </Text>
                )}
              </View>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}
