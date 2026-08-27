import { router } from "expo-router";
import { View } from "react-native";

import { formatDate, labelize } from "@re/shared";

import { Button, Card, Divider, Heading, Muted, Screen, Text } from "../../src/components/ui";
import { setLocale } from "../../src/i18n";
import { api } from "../../src/lib/api";
import { useAuth } from "../../src/lib/auth-store";
import { useMyLeads, useMyViewings, usePreferences } from "../../src/hooks/queries";

export default function ProfileScreen() {
  const { status, user, setUser, signOut } = useAuth();
  const authed = status === "authed";
  const prefs = usePreferences(authed);
  const leads = useMyLeads(authed);
  const viewings = useMyViewings(authed);

  if (!authed) {
    return (
      <Screen>
        <Heading>Profile</Heading>
        <Card className="mt-6 gap-3">
          <Text className="text-ink-700">Sign in to sync your preferences and requests.</Text>
          <Button label="Sign in" onPress={() => router.push("/(auth)/sign-in")} />
        </Card>
      </Screen>
    );
  }

  return (
    <Screen>
      <Heading>{user?.full_name ?? user?.email ?? "Profile"}</Heading>
      <Muted>{user?.email}</Muted>

      <Card className="mt-4 gap-1.5">
        <Text className="font-semibold text-ink-900">Preferences</Text>
        {prefs.data ? (
          <>
            {prefs.data.budget && <Row k="Budget" v={`${prefs.data.budget} EGP`} />}
            {prefs.data.monthly_budget && <Row k="Monthly" v={`${prefs.data.monthly_budget} EGP`} />}
            {(prefs.data.locations ?? []).length > 0 && (
              <Row k="Areas" v={(prefs.data.locations ?? []).join(", ")} />
            )}
            {prefs.data.bedrooms != null && <Row k="Bedrooms" v={String(prefs.data.bedrooms)} />}
            {prefs.data.purpose && <Row k="Purpose" v={labelize(prefs.data.purpose)} />}
          </>
        ) : (
          <Muted>Loading…</Muted>
        )}
        <Button
          label="Update in onboarding"
          variant="ghost"
          className="mt-2"
          onPress={() => router.push("/onboarding")}
        />
      </Card>

      <Card className="mt-4 gap-1.5">
        <Text className="font-semibold text-ink-900">Viewing requests</Text>
        {(viewings.data ?? []).length === 0 ? (
          <Muted>None yet.</Muted>
        ) : (
          (viewings.data ?? []).map((v) => (
            <Row key={v.id} k={`Unit ${v.unit_id ?? "—"}`} v={`${v.status} · ${formatDate(v.requested_at)}`} />
          ))
        )}
      </Card>

      <Card className="mt-4 gap-1.5">
        <Text className="font-semibold text-ink-900">Leads</Text>
        {(leads.data ?? []).length === 0 ? (
          <Muted>None yet.</Muted>
        ) : (
          (leads.data ?? []).map((l) => (
            <Row key={l.id} k={`Lead #${l.id}`} v={`${l.status} · score ${l.lead_score}`} />
          ))
        )}
      </Card>

      <Divider />
      <View className="flex-row gap-2">
        <Button label="العربية" variant="secondary" className="flex-1" onPress={() => void setLocale("ar")} />
        <Button label="English" variant="secondary" className="flex-1" onPress={() => void setLocale("en")} />
      </View>
      <Button
        label="Log out"
        variant="ghost"
        className="mt-3"
        onPress={() => {
          setUser(null);
          void signOut();
          router.replace("/");
        }}
      />
      <Muted className="mt-2 text-center text-xs">Refresh profile</Muted>
      <Button
        label="Reload"
        variant="ghost"
        className="mt-1"
        onPress={async () => {
          try {
            setUser(await api.auth.me());
          } catch {
            /* ignore */
          }
        }}
      />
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
