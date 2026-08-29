import { Tabs } from "expo-router";

import { TabBar } from "../../src/components/TabBar";

/**
 * Icons, labels and the active colour ramp live in `TabBar` — one table keyed
 * by route name, rather than five `tabBarIcon` closures. The haptic lives
 * there too, so `screenListeners` would only double-fire it.
 */
export default function TabsLayout() {
  return (
    <Tabs
      tabBar={(props) => <TabBar {...props} />}
      screenOptions={{ headerShown: false }}
    >
      <Tabs.Screen name="index" options={{ title: "Home" }} />
      <Tabs.Screen name="explore" options={{ title: "Explore" }} />
      <Tabs.Screen name="ai" options={{ title: "Assistant" }} />
      <Tabs.Screen name="saved" options={{ title: "Saved" }} />
      <Tabs.Screen name="profile" options={{ title: "Profile" }} />
    </Tabs>
  );
}
