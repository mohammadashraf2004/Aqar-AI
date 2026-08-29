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
 * A detached rounded band with a filled capsule behind the active icon,
 * instead of the stock tinted-glyph bar every Expo app ships with. The
 * Assistant tab fills violet rather than teal — the same rule the rest of the
 * app follows, where violet always means "this is the AI", so the tab bar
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

const CAPSULE_H = 32;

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
              style={({ pressed }) => ({
                flex: 1,
                height: "100%",
                alignItems: "center",
                justifyContent: "center",
                opacity: pressed ? 0.6 : 1,
              })}
            >
              <View
                style={{
                  height: CAPSULE_H,
                  minWidth: 54,
                  borderRadius: 999,
                  alignItems: "center",
                  justifyContent: "center",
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
              </View>
              <Text
                numberOfLines={1}
                style={{
                  marginTop: 4,
                  fontSize: 10.5,
                  fontFamily: focused ? "Rubik_600SemiBold" : "Rubik_400Regular",
                  color: focused ? cfg.tint : colors.ink[400],
                }}
              >
                {cfg.label}
              </Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}
