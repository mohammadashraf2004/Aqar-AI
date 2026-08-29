import { router } from "expo-router";
import {
  CalendarCheck,
  ChevronRight,
  Globe,
  Languages,
  LogOut,
  SlidersHorizontal,
  UserRound,
  Wallet,
} from "lucide-react-native";
import { useRef } from "react";
import { Alert, ScrollView, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { colors, formatDate, formatEgpFromDecimal, labelize } from "@re/shared";

import {
  ListGroup,
  ListRow,
  Sheet,
  Touchable,
  refreshControl,
  type SheetHandle,
} from "../../src/components/native";
import {
  Badge,
  Button,
  Card,
  Display,
  GradientPanel,
  Muted,
  Stack,
  Text,
} from "../../src/components/ui";
import { setLocale } from "../../src/i18n";
import { haptic } from "../../src/lib/haptics";
import { useAuth } from "../../src/lib/auth-store";
import { useMyLeads, useMyViewings, usePreferences } from "../../src/hooks/queries";

export default function ProfileScreen() {
  const { status, user, setUser, signOut } = useAuth();
  const authed = status === "authed";
  const prefs = usePreferences(authed);
  const leads = useMyLeads(authed);
  const viewings = useMyViewings(authed);
  const langSheet = useRef<SheetHandle>(null);

  if (!authed) {
    return (
      <SafeAreaView edges={["top"]} className="flex-1 bg-surface-50 px-5">
        <Display className="py-4">Profile</Display>
        <Card className="items-center gap-3 py-10" elevation="none">
          <View className="h-14 w-14 items-center justify-center rounded-pill bg-surface-100">
            <UserRound size={24} color={colors.ink[300]} strokeWidth={1.75} />
          </View>
          <Text className="text-center text-ink-700">
            Sign in to sync your preferences and requests.
          </Text>
          <Button
            label="Sign in"
            fullWidth={false}
            onPress={() => router.push("/(auth)/sign-in")}
          />
        </Card>
      </SafeAreaView>
    );
  }

  const p = prefs.data;
  const initial = (user?.full_name ?? user?.email ?? "?").charAt(0).toUpperCase();
  const viewingList = viewings.data ?? [];
  const leadList = leads.data ?? [];

  /** Destructive actions go through the platform's own confirm dialog. */
  function confirmSignOut() {
    Alert.alert("Sign out?", "You'll need to sign in again to see your saved properties.", [
      { text: "Cancel", style: "cancel" },
      {
        text: "Sign out",
        style: "destructive",
        onPress: () => {
          haptic.tap();
          setUser(null);
          void signOut();
          router.replace("/");
        },
      },
    ]);
  }

  return (
    <SafeAreaView edges={["top"]} className="flex-1 bg-surface-50">
      <ScrollView
        contentContainerStyle={{ padding: 20, paddingBottom: 32 }}
        showsVerticalScrollIndicator={false}
        refreshControl={refreshControl(prefs.isRefetching, () => {
          void prefs.refetch();
          void viewings.refetch();
          void leads.refetch();
        })}
      >
        <Stack gap={24}>
          {/* Identity. Profile is otherwise a column of white row groups, so
              the account itself carries the colour and anchors the screen. */}
          <GradientPanel ramp="brand" className="flex-row items-center gap-3.5 p-4">
            <View className="h-14 w-14 items-center justify-center rounded-pill bg-white/20">
              <Text className="font-bold text-2xl text-white">{initial}</Text>
            </View>
            <View className="flex-1">
              <Text className="font-bold text-xl text-white" numberOfLines={1}>
                {user?.full_name ?? "Welcome"}
              </Text>
              <Text className="text-sm text-brand-100" numberOfLines={1}>
                {user?.email}
              </Text>
            </View>
          </GradientPanel>

          {/* Preferences */}
          <ListGroup title="Preferences">
            <ListRow
              icon={Wallet}
              label="Budget"
              value={p?.budget != null ? formatEgpFromDecimal(p.budget) : "Not set"}
            />
            <ListRow
              icon={Wallet}
              label="Monthly"
              value={p?.monthly_budget != null ? formatEgpFromDecimal(p.monthly_budget) : "Not set"}
            />
            <ListRow
              icon={Globe}
              label="Areas"
              value={(p?.locations ?? []).length > 0 ? (p?.locations ?? []).join(", ") : "Any"}
            />
            <ListRow
              icon={SlidersHorizontal}
              label="Edit preferences"
              onPress={() => router.push("/onboarding")}
              accessory={<ChevronRight size={17} color={colors.ink[300]} strokeWidth={2} />}
              last
            />
          </ListGroup>

          {/* Viewings */}
          <ListGroup title="Viewing requests">
            {viewingList.length === 0 ? (
              <ListRow icon={CalendarCheck} label="No viewing requests yet" last />
            ) : (
              viewingList.map((v, i) => (
                <ListRow
                  key={v.id}
                  icon={CalendarCheck}
                  label={`Unit ${v.unit_id ?? "—"}`}
                  value={formatDate(v.requested_at)}
                  accessory={
                    <Badge tone={v.status === "confirmed" ? "success" : "neutral"}>
                      {v.status}
                    </Badge>
                  }
                  last={i === viewingList.length - 1}
                />
              ))
            )}
          </ListGroup>

          {/* Enquiries */}
          {leadList.length > 0 && (
            <ListGroup title="Your enquiries">
              {leadList.map((l, i) => (
                <ListRow
                  key={l.id}
                  label={`Enquiry #${l.id}`}
                  accessory={
                    <Badge tone={l.status === "won" ? "success" : "brand"}>
                      {labelize(l.status)}
                    </Badge>
                  }
                  last={i === leadList.length - 1}
                />
              ))}
            </ListGroup>
          )}

          {/* App */}
          <ListGroup title="App">
            <ListRow
              icon={Languages}
              label="Language"
              value="English"
              onPress={() => langSheet.current?.open()}
              accessory={<ChevronRight size={17} color={colors.ink[300]} strokeWidth={2} />}
            />
            <ListRow icon={LogOut} label="Sign out" destructive onPress={confirmSignOut} last />
          </ListGroup>
        </Stack>
      </ScrollView>

      {/* Language picker — a sheet, not an inline pair of buttons */}
      <Sheet ref={langSheet} title="Language" snapPoints={["32%"]} scrollable={false}>
        {[
          { code: "ar" as const, label: "العربية", sub: "Arabic" },
          { code: "en" as const, label: "English", sub: "English" },
        ].map((l) => (
          <Touchable
            key={l.code}
            feedback="select"
            accessibilityLabel={l.sub}
            onPress={() => {
              void setLocale(l.code);
              langSheet.current?.close();
            }}
            style={{
              paddingVertical: 16,
              borderBottomWidth: 1,
              borderBottomColor: colors.surface[100],
            }}
          >
            <Text className="text-base text-ink-900">{l.label}</Text>
            <Muted className="text-xs">{l.sub}</Muted>
          </Touchable>
        ))}
      </Sheet>
    </SafeAreaView>
  );
}
