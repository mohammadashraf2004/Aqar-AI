import { type LucideIcon } from "lucide-react-native";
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

import { colors, touch } from "@re/shared";

import { haptic as haptics } from "../lib/haptics";
import { pressOpacity, ripple } from "../lib/platform";

/* ── Screen ──────────────────────────────────────────────────────────────── */

export function Screen({
  children,
  scroll = true,
  className,
  padded = true,
  edges = ["top"],
}: {
  children: ReactNode;
  scroll?: boolean;
  className?: string;
  padded?: boolean;
  edges?: ("top" | "bottom" | "left" | "right")[];
}) {
  const pad = padded ? 20 : 0;
  return (
    <SafeAreaView edges={edges} className="flex-1 bg-surface-50">
      {scroll ? (
        <ScrollView
          className={`flex-1 ${className ?? ""}`}
          contentContainerStyle={{ padding: pad, paddingBottom: 48 }}
          showsVerticalScrollIndicator={false}
        >
          {children}
        </ScrollView>
      ) : (
        <View className={`flex-1 ${className ?? ""}`} style={{ padding: pad }}>
          {children}
        </View>
      )}
    </SafeAreaView>
  );
}

/* ── Surfaces ────────────────────────────────────────────────────────────── */

type Elevation = "none" | "sm" | "md" | "lg";

const ELEVATION: Record<Elevation, object> = {
  none: {},
  sm: { shadowColor: "#0B1220", shadowOpacity: 0.06, shadowRadius: 8, shadowOffset: { width: 0, height: 2 }, elevation: 1 },
  md: { shadowColor: "#0B1220", shadowOpacity: 0.08, shadowRadius: 20, shadowOffset: { width: 0, height: 6 }, elevation: 3 },
  lg: { shadowColor: "#0B1220", shadowOpacity: 0.12, shadowRadius: 40, shadowOffset: { width: 0, height: 16 }, elevation: 8 },
};

export function Card({
  children,
  className,
  elevation = "sm",
  bordered = true,
  ...rest
}: ViewProps & { children: ReactNode; elevation?: Elevation; bordered?: boolean }) {
  return (
    <View
      className={`rounded-lg bg-surface-0 p-4 ${bordered ? "border border-surface-200" : ""} ${className ?? ""}`}
      style={ELEVATION[elevation]}
      {...rest}
    >
      {children}
    </View>
  );
}

/* ── Typography ──────────────────────────────────────────────────────────── */

export function Text({ className, ...rest }: TextProps & { className?: string }) {
  return <RNText className={`font-sans text-base text-ink-700 ${className ?? ""}`} {...rest} />;
}

export function Display({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <RNText className={`font-bold text-3xl tracking-tight text-ink-900 ${className ?? ""}`}>
      {children}
    </RNText>
  );
}

export function Heading({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <RNText className={`font-bold text-2xl tracking-tight text-ink-900 ${className ?? ""}`}>
      {children}
    </RNText>
  );
}

export function Subheading({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <RNText className={`font-semibold text-lg text-ink-900 ${className ?? ""}`}>{children}</RNText>
  );
}

/** Small uppercase section label. */
export function Eyebrow({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <RNText
      className={`font-semibold text-xs uppercase text-ink-400 ${className ?? ""}`}
      style={{ letterSpacing: 1.2 }}
    >
      {children}
    </RNText>
  );
}

export function Muted({
  children,
  className,
  ...rest
}: TextProps & { children: ReactNode; className?: string }) {
  return (
    <RNText className={`font-sans text-sm text-ink-500 ${className ?? ""}`} {...rest}>
      {children}
    </RNText>
  );
}

/* ── Button ──────────────────────────────────────────────────────────────── */

type ButtonVariant = "primary" | "secondary" | "ghost" | "ai" | "danger" | "onDark";
type ButtonSize = "sm" | "md" | "lg";

const SURFACE: Record<ButtonVariant, string> = {
  primary: "bg-brand-700",
  secondary: "bg-surface-100 border border-surface-200",
  ghost: "bg-transparent",
  ai: "bg-ai-600",
  danger: "bg-danger-600",
  // translucent fill for use on dark surfaces — label stays white for contrast
  onDark: "bg-white/15 border border-white/20",
};
const LABEL: Record<ButtonVariant, string> = {
  primary: "text-white",
  secondary: "text-ink-800",
  ghost: "text-brand-700",
  ai: "text-white",
  danger: "text-white",
  onDark: "text-white",
};
const SPINNER: Record<ButtonVariant, string> = {
  primary: "#FFFFFF",
  secondary: colors.ink[700],
  ghost: colors.brand[700],
  ai: "#FFFFFF",
  danger: "#FFFFFF",
  onDark: "#FFFFFF",
};
const SIZING: Record<ButtonSize, { h: number; px: number; text: string; icon: number }> = {
  sm: { h: touch.min, px: 14, text: "text-sm", icon: 16 },
  md: { h: touch.comfortable, px: 18, text: "text-base", icon: 18 },
  lg: { h: touch.large, px: 22, text: "text-base", icon: 20 },
};

export function Button({
  label,
  onPress,
  variant = "primary",
  size = "md",
  loading = false,
  disabled = false,
  className,
  icon: Icon,
  fullWidth = true,
  haptic: feedback = "tap",
}: {
  label: string;
  onPress?: () => void;
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
  disabled?: boolean;
  className?: string;
  icon?: LucideIcon;
  fullWidth?: boolean;
  /** Which haptic fires on press; `none` for low-stakes repeated taps. */
  haptic?: "none" | "select" | "tap" | "press";
}) {
  const s = SIZING[size];
  const inert = disabled || loading;
  return (
    <Pressable
      onPress={
        onPress &&
        (() => {
          if (feedback !== "none") haptics[feedback]();
          onPress();
        })
      }
      disabled={inert}
      android_ripple={ripple("#FFFFFF")}
      // Opacity-only press feedback — never shifts layout bounds (pro-rules).
      style={({ pressed }) => ({
        height: s.h,
        paddingHorizontal: s.px,
        opacity: inert ? 0.45 : pressOpacity(pressed, 0.82),
        alignSelf: fullWidth ? "stretch" : "flex-start",
        overflow: "hidden",
      })}
      className={`flex-row items-center justify-center gap-2 rounded-md ${SURFACE[variant]} ${className ?? ""}`}
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityState={{ disabled: inert, busy: loading }}
    >
      {loading ? (
        <ActivityIndicator size="small" color={SPINNER[variant]} />
      ) : (
        <>
          {Icon && <Icon size={s.icon} color={SPINNER[variant]} strokeWidth={2} />}
          <RNText className={`font-semibold ${s.text} ${LABEL[variant]}`}>{label}</RNText>
        </>
      )}
    </Pressable>
  );
}

/** Square icon-only control. Always needs an accessible label. */
export function IconButton({
  icon: Icon,
  onPress,
  label,
  variant = "secondary",
  size = touch.min,
}: {
  icon: LucideIcon;
  onPress?: () => void;
  label: string;
  variant?: ButtonVariant;
  size?: number;
}) {
  return (
    <Pressable
      onPress={onPress}
      style={({ pressed }) => ({ width: size, height: size, opacity: pressed ? 0.75 : 1 })}
      className={`items-center justify-center rounded-md ${SURFACE[variant]}`}
      accessibilityRole="button"
      accessibilityLabel={label}
      hitSlop={8}
    >
      <Icon size={20} color={SPINNER[variant]} strokeWidth={2} />
    </Pressable>
  );
}

/* ── Chip ────────────────────────────────────────────────────────────────── */

export function Chip({
  label,
  selected = false,
  onPress,
  icon: Icon,
}: {
  label: string;
  selected?: boolean;
  onPress?: () => void;
  icon?: LucideIcon;
}) {
  return (
    <Pressable
      onPress={
        onPress &&
        (() => {
          haptics.select();
          onPress();
        })
      }
      android_ripple={ripple(selected ? "#FFFFFF" : colors.ink[900])}
      // 40pt tall + hitSlop clears the 44/48 minimum without visual bulk.
      style={({ pressed }) => ({ opacity: pressOpacity(pressed, 0.75), minHeight: 40, overflow: "hidden" })}
      className={`flex-row items-center gap-1.5 rounded-pill border px-4 py-2 ${
        selected ? "border-brand-700 bg-brand-700" : "border-surface-200 bg-surface-0"
      }`}
      accessibilityRole="button"
      accessibilityState={{ selected }}
      accessibilityLabel={label}
      hitSlop={6}
    >
      {Icon && (
        <Icon size={14} color={selected ? "#FFFFFF" : colors.ink[500]} strokeWidth={2} />
      )}
      <RNText
        className={`text-sm ${selected ? "font-semibold text-white" : "font-sans text-ink-600"}`}
      >
        {label}
      </RNText>
    </Pressable>
  );
}

/* ── Badge ───────────────────────────────────────────────────────────────── */

type Tone = "neutral" | "success" | "warning" | "danger" | "brand" | "ai" | "gold";

const BADGE: Record<Tone, string> = {
  neutral: "bg-surface-100 text-ink-500",
  success: "bg-success-50 text-success-700",
  warning: "bg-warning-50 text-warning-700",
  danger: "bg-danger-50 text-danger-700",
  brand: "bg-brand-50 text-brand-700",
  ai: "bg-ai-50 text-ai-700",
  gold: "bg-gold-50 text-gold-700",
};

export function Badge({
  children,
  tone = "neutral",
  icon: Icon,
}: {
  children: ReactNode;
  tone?: Tone;
  icon?: LucideIcon;
}) {
  const [bg, fg] = BADGE[tone].split(" ");
  return (
    <View className={`flex-row items-center gap-1 self-start rounded-pill px-2.5 py-1 ${bg}`}>
      {Icon && <Icon size={11} strokeWidth={2.5} color={colors.ink[600]} />}
      <RNText className={`font-semibold text-xs ${fg}`}>{children}</RNText>
    </View>
  );
}

/* ── Misc ────────────────────────────────────────────────────────────────── */

export function Skeleton({ className }: { className?: string }) {
  return <View className={`animate-pulse rounded-sm bg-surface-200 ${className ?? ""}`} />;
}

export function Divider({ className }: { className?: string }) {
  return <View className={`h-px bg-surface-200 ${className ?? ""}`} />;
}

/** Section header with an optional trailing action. */
export function SectionHeader({
  title,
  action,
  onAction,
}: {
  title: string;
  action?: string;
  onAction?: () => void;
}) {
  return (
    <View className="mb-3 flex-row items-center justify-between">
      <Subheading>{title}</Subheading>
      {action && (
        <Pressable onPress={onAction} hitSlop={8} accessibilityRole="button">
          <RNText className="font-semibold text-sm text-brand-700">{action}</RNText>
        </Pressable>
      )}
    </View>
  );
}

/** Vertical rhythm helper — keeps section spacing on the 8pt scale. */
export function Stack({
  children,
  gap = 16,
  className,
}: {
  children: ReactNode;
  gap?: number;
  className?: string;
}) {
  return (
    <View className={className} style={{ gap }}>
      {children}
    </View>
  );
}
