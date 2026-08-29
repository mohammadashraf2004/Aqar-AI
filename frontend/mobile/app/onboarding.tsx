import { router } from "expo-router";
import { useState } from "react";
import { View } from "react-native";

import { EGYPT_LOCATIONS, LEAD_PURPOSES, labelize, type UserPreferencesInput } from "@re/shared";

import { Button, Chip, Field, Heading, Muted, Screen } from "../src/components/ui";
import { useAuth } from "../src/lib/auth-store";
import { useSetPreferences } from "../src/hooks/queries";

/** Digits only — the field accepts "1,200,000" and "1.2m" alike. */
function toNumber(text: string): number | undefined {
  const digits = text.replace(/[^\d]/g, "");
  return digits ? Number(digits) : undefined;
}

/**
 * Onboarding is one of the few places where a step counter earns its keep:
 * the questions really are a sequence, and knowing how much is left is what
 * stops people abandoning halfway.
 */
function Progress({ step, total }: { step: number; total: number }) {
  return (
    <View className="flex-row gap-1.5" accessibilityLabel={`Step ${step + 1} of ${total}`}>
      {Array.from({ length: total }).map((_, i) => (
        <View
          key={i}
          className={`h-1 flex-1 rounded-pill ${i <= step ? "bg-brand-600" : "bg-surface-200"}`}
        />
      ))}
    </View>
  );
}

export default function Onboarding() {
  const authed = useAuth((s) => s.status === "authed");
  const save = useSetPreferences();
  const [step, setStep] = useState(0);
  const [prefs, setPrefs] = useState<Partial<UserPreferencesInput>>({
    locations: [],
    property_types: [],
  });

  function toggleLoc(l: string) {
    setPrefs((p) => {
      const cur = p.locations ?? [];
      return { ...p, locations: cur.includes(l) ? cur.filter((x) => x !== l) : [...cur, l] };
    });
  }

  const steps = [
    {
      title: "How can we help you?",
      body: (
        <View className="flex-row flex-wrap gap-2">
          {LEAD_PURPOSES.map((p) => (
            <Chip
              key={p}
              label={labelize(p)}
              selected={prefs.purpose === p}
              onPress={() => setPrefs((s) => ({ ...s, purpose: p }))}
            />
          ))}
        </View>
      ),
    },
    {
      title: "What's your approximate budget?",
      body: (
        <View className="gap-4">
          <Field
            label="Total budget (EGP)"
            placeholder="Optional"
            keyboardType="numeric"
            onChangeText={(t) => setPrefs((s) => ({ ...s, budget: toNumber(t) }))}
          />
          <Field
            label="Down payment (EGP)"
            placeholder="Optional"
            keyboardType="numeric"
            onChangeText={(t) => setPrefs((s) => ({ ...s, down_payment: toNumber(t) }))}
          />
          <Field
            label="Monthly payment (EGP)"
            placeholder="Optional"
            hint="Helps us match you to a payment plan."
            keyboardType="numeric"
            onChangeText={(t) => setPrefs((s) => ({ ...s, monthly_budget: toNumber(t) }))}
          />
        </View>
      ),
    },
    {
      title: "Where are you interested in?",
      body: (
        <View className="flex-row flex-wrap gap-2">
          {EGYPT_LOCATIONS.map((l) => (
            <Chip
              key={l}
              label={l}
              selected={(prefs.locations ?? []).includes(l)}
              onPress={() => toggleLoc(l)}
            />
          ))}
        </View>
      ),
    },
  ];

  const current = steps[step]!;
  const last = step === steps.length - 1;

  async function finish() {
    if (authed) {
      try {
        await save.mutateAsync(prefs);
      } catch {
        /* non-blocking */
      }
    }
    router.replace("/(tabs)");
  }

  return (
    <Screen
      onBack={step > 0 ? () => setStep((s) => s - 1) : undefined}
      onClose={() => router.replace("/(tabs)")}
    >
      <Progress step={step} total={steps.length} />
      <Muted className="mt-3">
        Step {step + 1} of {steps.length}
      </Muted>
      <Heading className="mt-1">{current.title}</Heading>
      <View className="mt-6">{current.body}</View>

      <View className="mt-8 flex-row gap-2">
        {step > 0 && (
          <Button
            label="Back"
            variant="secondary"
            className="flex-1"
            onPress={() => setStep((s) => s - 1)}
          />
        )}
        <Button
          label={last ? "Get started" : "Next"}
          size="lg"
          className="flex-[1.6]"
          loading={save.isPending}
          haptic={last ? "press" : "tap"}
          onPress={() => (last ? void finish() : setStep((s) => s + 1))}
        />
      </View>
      <Button
        label="Skip for now"
        variant="ghost"
        className="mt-2"
        onPress={() => router.replace("/(tabs)")}
      />
    </Screen>
  );
}
