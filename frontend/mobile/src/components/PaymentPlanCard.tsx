import { View } from "react-native";

import { type PaymentPlanOut, formatEgp } from "@re/shared";

import { Card, Muted, Text } from "./ui";

/** Renders backend-calculated payment values ONLY (frontend spec §22). */
export function PaymentPlanCard({
  plan,
  unitPricePiastres,
}: {
  plan: PaymentPlanOut;
  unitPricePiastres: number;
}) {
  const total = plan.total_price_piastres ?? unitPricePiastres;
  const down = plan.down_payment_piastres ?? 0;
  const remaining = Math.max(total - down, 0);
  const rows: [string, string][] = [
    ["Unit price", formatEgp(total)],
    ["Down payment", formatEgp(down)],
    ["Remaining", formatEgp(remaining)],
  ];
  if (plan.installment_piastres != null)
    rows.push([`Installment (${plan.installment_frequency})`, formatEgp(plan.installment_piastres)]);
  if (plan.installment_period_months != null)
    rows.push(["Duration", `${Math.round(plan.installment_period_months / 12)} years`]);
  if (plan.maintenance_piastres != null)
    rows.push(["Maintenance", formatEgp(plan.maintenance_piastres)]);
  if (plan.balloon_payment_piastres != null)
    rows.push(["Balloon payment", formatEgp(plan.balloon_payment_piastres)]);

  return (
    <Card className="gap-2">
      {plan.name && <Text className="text-base font-semibold text-ink-900">{plan.name}</Text>}
      {rows.map(([k, v]) => (
        <View key={k} className="flex-row justify-between">
          <Muted>{k}</Muted>
          <Text className="font-medium text-ink-800">{v}</Text>
        </View>
      ))}
      <Muted className="mt-1 text-xs">Values calculated by the platform.</Muted>
    </Card>
  );
}
