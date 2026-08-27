import { type ReactNode } from "react";
import { View } from "react-native";

import { normalizeError } from "@re/shared";

import { Button, Card, Muted, Skeleton, Text } from "./ui";

export function ErrorState({
  error,
  onRetry,
}: {
  error: unknown;
  onRetry?: () => void;
}) {
  const { message } = normalizeError(error);
  return (
    <Card className="items-center gap-3">
      <Text className="text-center text-ink-700">{message}</Text>
      {onRetry && <Button label="Try again" variant="secondary" onPress={onRetry} />}
    </Card>
  );
}

export function EmptyState({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
}) {
  return (
    <Card className="items-center gap-2">
      <Text className="text-center text-base font-semibold text-ink-800">{title}</Text>
      {subtitle && <Muted className="text-center">{subtitle}</Muted>}
      {action}
    </Card>
  );
}

export function CardSkeletonList({ count = 3 }: { count?: number }) {
  return (
    <View className="gap-3">
      {Array.from({ length: count }).map((_, i) => (
        <Card key={i} className="gap-2">
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-4 w-2/3" />
          <Skeleton className="h-4 w-1/3" />
        </Card>
      ))}
    </View>
  );
}

export function DemoBadge() {
  return (
    <View className="self-start rounded bg-amber-100 px-1.5 py-0.5">
      <Text className="text-[10px] font-bold uppercase text-amber-700">Demo</Text>
    </View>
  );
}
