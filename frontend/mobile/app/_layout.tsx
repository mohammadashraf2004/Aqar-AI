import "../global.css";
import "../src/i18n";

import { decode as b64decode, encode as b64encode } from "base-64";

// RN has no atob/btoa; the Gemini Live audio pipeline needs them. No-ops on web.
if (typeof globalThis.atob === "undefined") globalThis.atob = b64decode;
if (typeof globalThis.btoa === "undefined") globalThis.btoa = b64encode;

import {
  Rubik_400Regular,
  Rubik_500Medium,
  Rubik_600SemiBold,
  Rubik_700Bold,
  useFonts,
} from "@expo-google-fonts/rubik";
import { BottomSheetModalProvider } from "@gorhom/bottom-sheet";
import { QueryClientProvider } from "@tanstack/react-query";
import { Stack, usePathname } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useEffect } from "react";
import { ActivityIndicator, View } from "react-native";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { colors } from "@re/shared";

import { api } from "../src/lib/api";
import { useAuth } from "../src/lib/auth-store";
import { isIOS, sheetPresentation, stackAnimation } from "../src/lib/platform";
import { queryClient } from "../src/lib/query";

/**
 * Screens whose top edge is a saturated/photographic surface, so the status
 * bar glyphs have to invert to stay legible.
 *
 * This lives here, driven by the route, rather than in each screen's focus
 * effect: on first mount React runs a child's effects *before* its parent's,
 * so a screen asking for light glyphs was immediately overwritten by this
 * layout's own `<StatusBar>` — the home masthead shipped with unreadable dark
 * glyphs on dark teal. One reactive declaration can't race itself.
 */
function wantsLightStatusBar(pathname: string): boolean {
  return (
    pathname === "/" ||
    pathname === "/index" ||
    pathname === "/voice" ||
    pathname.startsWith("/property/")
  );
}

export default function RootLayout() {
  const hydrate = useAuth((s) => s.hydrate);
  const pathname = usePathname();
  // Rubik carries both Latin and Arabic — one voice in either direction.
  const [fontsLoaded] = useFonts({
    Rubik_400Regular,
    Rubik_500Medium,
    Rubik_600SemiBold,
    Rubik_700Bold,
  });

  // Restoring the session restores the *tokens*; the profile is not in secure
  // storage, so on a cold start the account card greeted a signed-in user with
  // "?" and "Welcome" and no email until they signed in again. Fetch it once
  // the tokens are back. Best-effort: a failure here just leaves the card
  // unpersonalised, and an expired token is handled by the client's refresh.
  //
  // It lives here rather than in the store because `api` reads the store, and
  // the store importing it back would close a require cycle.
  useEffect(() => {
    void hydrate().then(() => {
      const { status, user, setUser } = useAuth.getState();
      if (status !== "authed" || user) return;
      api.auth
        .me()
        .then(setUser)
        .catch(() => undefined);
    });
  }, [hydrate]);

  return (
    <GestureHandlerRootView style={{ flex: 1 }}>
      <SafeAreaProvider>
        <QueryClientProvider client={queryClient}>
          <BottomSheetModalProvider>
            <StatusBar style={wantsLightStatusBar(pathname) ? "light" : "dark"} animated />
            {fontsLoaded ? (
              <Stack
                screenOptions={{
                  headerShown: false,
                  contentStyle: { backgroundColor: colors.surface[50] },
                  animation: stackAnimation,
                  // iOS edge-swipe back; Android uses the system back gesture.
                  gestureEnabled: true,
                  fullScreenGestureEnabled: isIOS,
                }}
              >
                <Stack.Screen name="(tabs)" />
                {/* Named for the leaf, not the `(auth)` group: the group has no
                    `_layout`, so its one route is hoisted into this navigator.
                    A group layout here would nest a second native stack inside
                    an iOS `formSheet`, which renders the sheet empty. */}
                <Stack.Screen
                  name="(auth)/sign-in"
                  options={{ presentation: sheetPresentation, sheetGrabberVisible: true }}
                />
                {/* Detail owns its own collapsing header — no nav bar. */}
                <Stack.Screen name="property/[id]" options={{ headerShown: false }} />
                <Stack.Screen
                  name="voice"
                  options={{ presentation: "fullScreenModal", animation: "fade" }}
                />
                <Stack.Screen
                  name="onboarding"
                  options={{ presentation: sheetPresentation, sheetGrabberVisible: true }}
                />
              </Stack>
            ) : (
              <View
                style={{
                  flex: 1,
                  alignItems: "center",
                  justifyContent: "center",
                  backgroundColor: colors.surface[50],
                }}
              >
                <ActivityIndicator color={colors.brand[700]} />
              </View>
            )}
          </BottomSheetModalProvider>
        </QueryClientProvider>
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}
