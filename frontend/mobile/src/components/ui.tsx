import { type ReactNode } from "react";
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  Text as RNText,
  type TextProps,
  View,
  type ViewProps,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { colors } from "@re/shared";

export function Screen({
  children,
  scroll = true,
  className,
}: {
  children: ReactNode;
  scroll?: boolean;
  className?: string;
}) {
  const Body = scroll ? ScrollView : View;
  return (
    <SafeAreaView edges={["top"]} className="flex-1 bg-surface-50">
      <Body
        className={`flex-1 ${className ?? ""}`}
        contentContainerStyle={scroll ? { padding: 16, paddingBottom: 40 } : undefined}
        style={!scroll ? { padding: 16 } : undefined}
      >
        {children}
      </Body>
    </SafeAreaView>
  );
}

export function Card({ children, className, ...rest }: ViewProps & { children: ReactNode }) {
  return (
    <View
      className={`rounded-xl bg-surface-0 p-4 ${className ?? ""}`}
      style={{ shadowColor: "#0B0F14", shadowOpacity: 0.06, shadowRadius: 12, elevation: 2 }}
      {...rest}
    >
      {children}
    </View>
  );
}

export function Text({ className, ...rest }: TextProps & { className?: string }) {
  return <RNText className={`text-ink-800 ${className ?? ""}`} {...rest} />;
}

export function Heading({ children, className }: { children: ReactNode; className?: string }) {
  return <Text className={`text-2xl font-bold text-ink-900 ${className ?? ""}`}>{children}</Text>;
}

export function Muted({ children, className }: { children: ReactNode; className?: string }) {
  return <Text className={`text-sm text-ink-400 ${className ?? ""}`}>{children}</Text>;
}

type ButtonVariant = "primary" | "secondary" | "ghost" | "ai";

export function Button({
  label,
  onPress,
  variant = "primary",
  loading = false,
  disabled = false,
  className,
  leftIcon,
}: {
  label: string;
  onPress?: () => void;
  variant?: ButtonVariant;
  loading?: boolean;
  disabled?: boolean;
  className?: string;
  leftIcon?: ReactNode;
}) {
  const styles: Record<ButtonVariant, string> = {
    primary: "bg-brand-600",
    secondary: "bg-surface-200",
    ghost: "bg-transparent border border-surface-200",
    ai: "bg-ai-600",
  };
  const textStyles: Record<ButtonVariant, string> = {
    primary: "text-white",
    secondary: "text-ink-800",
    ghost: "text-ink-700",
    ai: "text-white",
  };
  return (
    <Pressable
      onPress={onPress}
      disabled={disabled || loading}
      className={`flex-row items-center justify-center gap-2 rounded-lg px-4 py-3 ${styles[variant]} ${
        disabled || loading ? "opacity-50" : ""
      } ${className ?? ""}`}
      accessibilityRole="button"
      accessibilityLabel={label}
    >
      {loading ? (
        <ActivityIndicator color={variant === "secondary" || variant === "ghost" ? colors.ink[700] : "#fff"} />
      ) : (
        <>
          {leftIcon}
          <RNText className={`text-base font-semibold ${textStyles[variant]}`}>{label}</RNText>
        </>
      )}
    </Pressable>
  );
}

export function Chip({
  label,
  selected = false,
  onPress,
}: {
  label: string;
  selected?: boolean;
  onPress?: () => void;
}) {
  return (
    <Pressable
      onPress={onPress}
      className={`rounded-full border px-3 py-1.5 ${
        selected ? "border-brand-600 bg-brand-50" : "border-surface-200 bg-surface-0"
      }`}
    >
      <RNText className={`text-sm ${selected ? "text-brand-700 font-semibold" : "text-ink-500"}`}>
        {label}
      </RNText>
    </Pressable>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <View className={`animate-pulse rounded-md bg-surface-200 ${className ?? ""}`} />;
}

export function Divider() {
  return <View className="my-3 h-px bg-surface-200" />;
}
