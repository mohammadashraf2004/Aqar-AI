import { ShieldCheck } from "lucide-react-native";
import { View } from "react-native";

import { type PaymentPlanOut, colors, formatEgp, labelize } from "@re/shared";

import { Card, Divider, Muted, Text } from "./ui";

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
  const downPct = total > 0 ? Math.round((down / total) * 100) : 0;

  const rows: [string, string][] = [
    ["Unit price", formatEgp(total)],
    ["Remaining", formatEgp(remaining)],
  ];
  if (plan.installment_period_months != null)
    rows.push(["Duration", `${Math.round(plan.installment_period_months / 12)} years`]);
  if (plan.maintenance_piastres != null)
    rows.push(["Maintenance", formatEgp(plan.maintenance_piastres)]);
  if (plan.balloon_payment_piastres != null)
    rows.push(["Balloon payment", formatEgp(plan.balloon_payment_piastres)]);

  return (
    <Card className="gap-0 p-0 overflow-hidden">
      {/* Headline figures */}
      <View className="bg-brand-50 p-4">
        {plan.name && (
          <Text className="mb-3 font-semibold text-base text-brand-900">{plan.name}</Text>
        )}
        <View className="flex-row">
          <View className="flex-1">
            <Muted className="text-xs">Down payment</Muted>
            <Text className="mt-0.5 font-bold text-xl text-ink-900">{formatEgp(down)}</Text>
            <Muted className="text-xs">{downPct}% of price</Muted>
          </View>
          {plan.installment_piastres != null && (
            <View className="flex-1 border-l border-brand-200 pl-4">
              <Muted className="text-xs">
                {labelize(plan.installment_frequency ?? "monthly")}
              </Muted>
              <Text className="mt-0.5 font-bold text-xl text-ink-900">
                {formatEgp(plan.installment_piastres)}
              </Text>
              <Muted className="text-xs">per instalment</Muted>
            </View>
          )}
        </View>

        {/* Down-payment share — a visual, not a second source of truth */}
        <View className="mt-3 h-1.5 overflow-hidden rounded-pill bg-brand-200">
          <View className="h-full rounded-pill bg-brand-700" style={{ width: `${downPct}%` }} />
        </View>
      </View>

      {/* Detail rows */}
      <View className="gap-2.5 p-4">
        {rows.map(([k, v]) => (
          <View key={k} className="flex-row items-center justify-between">
            <Muted>{k}</Muted>
            <Text className="font-medium text-sm text-ink-800">{v}</Text>
          </View>
        ))}
        <Divider className="my-1" />
        <View className="flex-row items-center gap-1.5">
          <ShieldCheck size={13} color={colors.ink[400]} strokeWidth={2} />
          <Muted className="text-xs">Calculated by the platform, not estimated.</Muted>
        </View>
      </View>
    </Card>
  );
}
