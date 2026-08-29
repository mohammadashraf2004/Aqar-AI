import { type ErrorBoundaryProps, router } from "expo-router";
import { AlertCircle, Building2, Lock, Mail } from "lucide-react-native";
import { useState } from "react";
import { Pressable, ScrollView, Text as RNText, View } from "react-native";

import {
  ApiError,
  colors,
  describeError,
  type FieldErrors,
  formatErrorReport,
  normalizeError,
  PASSWORD_MIN_LENGTH,
} from "@re/shared";

import { Segmented } from "../../src/components/native";
import { Button, Card, Field, Heading, Muted, Screen, Text } from "../../src/components/ui";
import { api } from "../../src/lib/api";
import { useAuth } from "../../src/lib/auth-store";

/**
 * TEMPORARY DIAGNOSTIC — remove once the iOS blank-sheet bug is resolved.
 *
 * This route renders as an empty white sheet on iOS in Expo Go. Expo Router
 * catches a route's render error and shows nothing unless the route exports its
 * own `ErrorBoundary`, so the failure is currently invisible. This surfaces it
 * on screen.
 *
 * Deliberately built from raw React Native primitives and inline styles only —
 * no `@re/shared`, no `src/components`, no NativeWind. Whatever breaks the
 * screen must not be able to break the thing reporting it.
 */
export function ErrorBoundary({ error, retry }: ErrorBoundaryProps) {
  return (
    <View style={{ flex: 1, backgroundColor: "#FFFFFF", padding: 20, paddingTop: 72 }}>
      <RNText style={{ fontSize: 17, fontWeight: "700", color: "#B42318", marginBottom: 12 }}>
        Sign-in failed to render
      </RNText>
      <ScrollView style={{ flex: 1 }}>
        <RNText selectable style={{ fontSize: 12, lineHeight: 18, color: "#101828" }}>
          {String(error?.message ?? error)}
          {"\n\n"}
          {String(error?.stack ?? "(no stack)")}
        </RNText>
      </ScrollView>
      <Pressable
        onPress={retry}
        style={{
          marginTop: 16,
          height: 48,
          borderRadius: 10,
          backgroundColor: "#101828",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <RNText style={{ color: "#FFFFFF", fontWeight: "600" }}>Retry</RNText>
      </Pressable>
    </View>
  );
}

type Mode = "in" | "up";

export default function SignIn() {
  const { setSession, setUser } = useAuth();
  const [mode, setMode] = useState<Mode>("in");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // The 422 message is "Please check the highlighted fields" — which is a lie
  // unless the per-field messages actually reach the fields. Without this the
  // server's real reason ("String should have at least 12 characters") was
  // parsed, thrown away, and the user was left with nothing to act on.
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});

  const tooShort = mode === "up" && password.length > 0 && password.length < PASSWORD_MIN_LENGTH;

  async function submit() {
    setBusy(true);
    setError(null);
    setFieldErrors({});
    // Which call failed matters: `register` and `login` return different codes
    // for the same typo, and `me` failing after a *successful* login is a token
    // bug, not a credential one. Without this the log can't tell them apart.
    let step: "register" | "login" | "me" = mode === "up" ? "register" : "login";
    try {
      if (mode === "up") {
        await api.auth.register(email, password);
      }
      step = "login";
      const tokens = await api.auth.login(email, password);
      await setSession(tokens);
      step = "me";
      setUser(await api.auth.me());
      router.back();
    } catch (err) {
      const report = describeError(err);
      // Goes to the Metro terminal. No password, and no email outside dev —
      // a log that leaks credentials is worse than no log.
      console.warn(
        `[auth] ${step} failed · ${formatErrorReport(report)}` +
          (__DEV__ ? ` · email=${email}` : ""),
      );
      const { message, fieldErrors: fields } = normalizeError(err);
      setFieldErrors(fields);
      // A 401 here is a rejected credential, not a stale session: the generic
      // copy ("Your session expired. Please sign in again.") is nonsense on the
      // screen you sign in from.
      setError(
        err instanceof ApiError && err.isAuth && step !== "me"
          ? "Incorrect email or password."
          : message,
      );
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
          error={fieldErrors.email}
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
          error={
            tooShort
              ? `Use at least ${PASSWORD_MIN_LENGTH} characters.`
              : fieldErrors.password
          }
          placeholder={
            mode === "in" ? "Your password" : `At least ${PASSWORD_MIN_LENGTH} characters`
          }
          hint={mode === "up" ? `Use ${PASSWORD_MIN_LENGTH} characters or more.` : undefined}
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
          disabled={!email.trim() || !password || tooShort}
          haptic="press"
          onPress={submit}
        />
      </Card>
    </Screen>
  );
}
