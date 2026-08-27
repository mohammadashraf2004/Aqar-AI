import { router } from "expo-router";
import { useState } from "react";
import { TextInput, View } from "react-native";

import { EGYPT_LOCATIONS, LEAD_PURPOSES, labelize, type UserPreferencesInput } from "@re/shared";

import { Button, Chip, Heading, Muted, Screen, Text } from "../src/components/ui";
import { useAuth } from "../src/lib/auth-store";
import { useSetPreferences } from "../src/hooks/queries";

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
        <View className="gap-2">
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
        <View className="gap-3">
          <Field
            label="Total budget (EGP)"
            onChange={(v) => setPrefs((s) => ({ ...s, budget: v }))}
          />
          <Field
            label="Down payment (EGP)"
            onChange={(v) => setPrefs((s) => ({ ...s, down_payment: v }))}
          />
          <Field
            label="Monthly payment (EGP)"
            onChange={(v) => setPrefs((s) => ({ ...s, monthly_budget: v }))}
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
    <Screen>
      <Muted>
        Step {step + 1} of {steps.length}
      </Muted>
      <Heading className="mt-2">{current.title}</Heading>
      <View className="mt-6">{current.body}</View>

      <View className="mt-8 flex-row gap-2">
        {step > 0 && (
          <Button label="Back" variant="ghost" className="flex-1" onPress={() => setStep((s) => s - 1)} />
        )}
        <Button
          label={last ? "Get started" : "Next"}
          className="flex-1"
          loading={save.isPending}
          onPress={() => (last ? void finish() : setStep((s) => s + 1))}
        />
      </View>
      <Button label="Skip" variant="ghost" className="mt-2" onPress={() => router.replace("/(tabs)")} />
    </Screen>
  );
}

function Field({ label, onChange }: { label: string; onChange: (v: number | undefined) => void }) {
  return (
    <View>
      <Text className="mb-1 text-xs font-semibold uppercase text-ink-400">{label}</Text>
      <TextInput
        keyboardType="numeric"
        placeholder="Optional"
        onChangeText={(t) => onChange(t ? Number(t.replace(/[^\d]/g, "")) : undefined)}
        className="rounded-lg bg-surface-100 px-4 py-3 text-ink-800"
      />
    </View>
  );
}
