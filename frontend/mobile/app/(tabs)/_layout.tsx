import { Tabs } from "expo-router";
import { Heart, Home, Search, Sparkles, User } from "lucide-react-native";

import { colors } from "@re/shared";

import { haptic } from "../../src/lib/haptics";
import { isAndroid, tabBar } from "../../src/lib/platform";

const ICON = 23;
const STROKE = 2;

export default function TabsLayout() {
  return (
    <Tabs
      // Tab changes are a "moving through a set" gesture — selection haptic.
      screenListeners={{ tabPress: () => haptic.select() }}
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.brand[700],
        tabBarInactiveTintColor: colors.ink[400],
        tabBarStyle: {
          backgroundColor: colors.surface[0],
          borderTopColor: colors.surface[200],
          borderTopWidth: tabBar.borderTopWidth,
          elevation: tabBar.elevation,
          height: tabBar.height,
          paddingTop: tabBar.paddingTop,
          paddingBottom: tabBar.paddingBottom,
        },
        tabBarLabelStyle: {
          fontSize: 11,
          fontFamily: "Rubik_500Medium",
          marginTop: 3,
        },
        tabBarItemStyle: { paddingVertical: 2 },
        // Labels stay: icon-only tabs are a recurring usability failure.
        tabBarShowLabel: true,
        // Android resizes the window for the keyboard, so the bar would
        // otherwise sit on top of it. iOS pans instead and needs the bar.
        tabBarHideOnKeyboard: isAndroid,
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: "Home",
          tabBarIcon: ({ color }) => <Home size={ICON} color={color} strokeWidth={STROKE} />,
        }}
      />
      <Tabs.Screen
        name="explore"
        options={{
          title: "Explore",
          tabBarIcon: ({ color }) => <Search size={ICON} color={color} strokeWidth={STROKE} />,
        }}
      />
      <Tabs.Screen
        name="ai"
        options={{
          title: "Assistant",
          tabBarIcon: ({ color }) => <Sparkles size={ICON} color={color} strokeWidth={STROKE} />,
        }}
      />
      <Tabs.Screen
        name="saved"
        options={{
          title: "Saved",
          tabBarIcon: ({ color }) => <Heart size={ICON} color={color} strokeWidth={STROKE} />,
        }}
      />
      <Tabs.Screen
        name="profile"
        options={{
          title: "Profile",
          tabBarIcon: ({ color }) => <User size={ICON} color={color} strokeWidth={STROKE} />,
        }}
      />
    </Tabs>
  );
}
