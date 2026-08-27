import { router } from "expo-router";
import { useState } from "react";
import { TextInput, View } from "react-native";

import { normalizeError } from "@re/shared";

import { Button, Card, Heading, Muted, Screen, Text } from "../../src/components/ui";
import { api } from "../../src/lib/api";
import { useAuth } from "../../src/lib/auth-store";

export default function SignIn() {
  const { setSession, setUser } = useAuth();
  const [mode, setMode] = useState<"in" | "up">("in");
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
    <Screen>
      <Heading>{mode === "in" ? "Welcome back" : "Create your account"}</Heading>
      <Muted className="mt-1">Sync preferences, save units, and request viewings.</Muted>

      <Card className="mt-6 gap-3">
        <TextInput
          value={email}
          onChangeText={setEmail}
          placeholder="Email"
          autoCapitalize="none"
          keyboardType="email-address"
          className="rounded-lg bg-surface-100 px-4 py-3 text-ink-800"
        />
        <TextInput
          value={password}
          onChangeText={setPassword}
          placeholder="Password"
          secureTextEntry
          className="rounded-lg bg-surface-100 px-4 py-3 text-ink-800"
        />
        {error && <Text className="text-sm text-danger">{error}</Text>}
        <Button
          label={mode === "in" ? "Sign in" : "Create account"}
          loading={busy}
          onPress={submit}
        />
      </Card>

      <View className="mt-4 flex-row justify-center">
        <Muted>{mode === "in" ? "New here?" : "Already have an account?"} </Muted>
        <Text
          className="font-semibold text-brand-700"
          onPress={() => setMode((m) => (m === "in" ? "up" : "in"))}
        >
          {mode === "in" ? "Create account" : "Sign in"}
        </Text>
      </View>
    </Screen>
  );
}
