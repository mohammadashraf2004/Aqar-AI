import { router } from "expo-router";
import { AlertCircle, Building2, Lock, Mail } from "lucide-react-native";
import { useState } from "react";
import { View } from "react-native";

import { colors, normalizeError } from "@re/shared";

import { Segmented } from "../../src/components/native";
import { Button, Card, Field, Heading, Muted, Screen, Text } from "../../src/components/ui";
import { api } from "../../src/lib/api";
import { useAuth } from "../../src/lib/auth-store";

type Mode = "in" | "up";

export default function SignIn() {
  const { setSession, setUser } = useAuth();
  const [mode, setMode] = useState<Mode>("in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      if (mode === "up") {
        await api.auth.register(email, password);
      }
      const tokens = await api.auth.login(email, password);
      await setSession(tokens);
      setUser(await api.auth.me());
      router.back();
    } catch (err) {
      setError(normalizeError(err).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    // Presented as a full-screen modal on Android, where the navigator draws no
    // header — without this the only way back is the hardware gesture.
    <Screen onClose={() => router.back()}>
      <View className="h-12 w-12 items-center justify-center rounded-md bg-brand-700">
        <Building2 size={24} color="#FFFFFF" strokeWidth={2} />
      </View>
      <Heading className="mt-5">
        {mode === "in" ? "Welcome back" : "Create your account"}
      </Heading>
      <Muted className="mt-1.5">
        Sync preferences, save units, and request viewings.
      </Muted>

      {/* Two exclusive options, both visible: a segmented control rather than
          a link buried under the form, where the second mode is easy to miss. */}
      <View className="mt-6">
        <Segmented<Mode>
          value={mode}
          onChange={(m) => {
            setMode(m);
            setError(null);
          }}
          options={[
            { value: "in", label: "Sign in" },
            { value: "up", label: "Create account" },
          ]}
        />
      </View>

      <Card className="mt-5 gap-4">
        <Field
          label="Email"
          icon={Mail}
          value={email}
          onChangeText={setEmail}
          placeholder="you@example.com"
          autoCapitalize="none"
          autoComplete="email"
          keyboardType="email-address"
        />
        <Field
          label="Password"
          icon={Lock}
          value={password}
          onChangeText={setPassword}
          placeholder={mode === "in" ? "Your password" : "At least 8 characters"}
          hint={mode === "up" ? "Use 8 characters or more." : undefined}
          secureTextEntry
          autoComplete={mode === "in" ? "current-password" : "new-password"}
        />

        {error && (
          <View className="flex-row items-start gap-2 rounded-sm bg-danger-50 p-3">
            <AlertCircle size={16} color={colors.danger[600]} strokeWidth={2} />
            <Text className="flex-1 text-sm text-danger-700">{error}</Text>
          </View>
        )}

        <Button
          label={mode === "in" ? "Sign in" : "Create account"}
          size="lg"
          loading={busy}
          disabled={!email.trim() || !password}
          haptic="press"
          onPress={submit}
        />
      </Card>
    </Screen>
  );
}
