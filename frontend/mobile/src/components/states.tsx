import { AlertCircle, type LucideIcon, SearchX } from "lucide-react-native";
import { type ReactNode } from "react";
import { View } from "react-native";

import { colors, normalizeError } from "@re/shared";

import { Button, Card, Muted, Skeleton, Subheading, Text } from "./ui";

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { message } = normalizeError(error);
  return (
    <Card className="items-center gap-3 py-8" elevation="none">
      <View className="h-12 w-12 items-center justify-center rounded-pill bg-danger-50">
        <AlertCircle size={22} color={colors.danger[600]} strokeWidth={2} />
      </View>
      <Text className="text-center text-ink-700">{message}</Text>
      {onRetry && (
        <Button label="Try again" variant="secondary" onPress={onRetry} fullWidth={false} />
      )}
    </Card>
  );
}

export function EmptyState({
  title,
  subtitle,
  action,
  icon: Icon = SearchX,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
  icon?: LucideIcon;
}) {
  return (
    <Card className="items-center gap-2 py-10" elevation="none">
      <View className="mb-1 h-14 w-14 items-center justify-center rounded-pill bg-surface-100">
        <Icon size={24} color={colors.ink[300]} strokeWidth={1.75} />
      </View>
      <Subheading className="text-center">{title}</Subheading>
      {subtitle && <Muted className="px-6 text-center">{subtitle}</Muted>}
      {action && <View className="mt-2">{action}</View>}
    </Card>
  );
}

/** Skeleton that mirrors PropertyCard's real geometry — avoids layout shift. */
export function CardSkeletonList({ count = 3 }: { count?: number }) {
  return (
    <View className="gap-4">
      {Array.from({ length: count }).map((_, i) => (
        <Card key={i} className="overflow-hidden p-0" elevation="sm">
          <Skeleton className="h-44 w-full rounded-none" />
          <View className="gap-2.5 p-4">
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-3 w-1/2" />
            <Skeleton className="h-3 w-2/5" />
            <Skeleton className="h-6 w-24 rounded-pill" />
          </View>
        </Card>
      ))}
    </View>
  );
}

export function DemoBadge() {
  return (
    <View className="self-start rounded-xs bg-gold-100 px-1.5 py-0.5">
      <Text className="font-bold text-[10px] uppercase text-gold-700">Demo</Text>
    </View>
  );
}
