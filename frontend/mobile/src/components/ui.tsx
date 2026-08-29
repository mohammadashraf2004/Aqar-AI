import { LinearGradient } from "expo-linear-gradient";
import { ChevronLeft, X, type LucideIcon } from "lucide-react-native";
import { useState, type ReactNode } from "react";
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text as RNText,
  TextInput,
  type TextInputProps,
  type TextProps,
  View,
  type ViewProps,
  type ViewStyle,
} from "react-native";
import { colors, radius, touch } from "@re/shared";

import { haptic as haptics } from "../lib/haptics";
import { pressOpacity, ripple } from "../lib/platform";
import { useSafeInsets } from "../lib/safe-area";
import { glow, gradient } from "../lib/theme";

/* ── Screen ──────────────────────────────────────────────────────────────── */

/**
 * A circular 44pt control for a screen's top row.
 *
 * Exists because the screens that need one are presented as full-screen modals
 * on Android, where the navigator draws no header — so without this there is
 * no visible way back at all, only the hardware gesture.
 */
function TopControl({
  icon: Icon,
  label,
  onPress,
}: {
  icon: LucideIcon;
  label: string;
  onPress: () => void;
}) {
  return (
    <Pressable
      onPress={onPress}
      cssInterop={false}
      hitSlop={8}
      accessibilityRole="button"
      accessibilityLabel={label}
      style={({ pressed }) => ({
        height: touch.min,
        width: touch.min,
        borderRadius: 999,
        alignItems: "center",
        justifyContent: "center",
        backgroundColor: colors.surface[100],
        opacity: pressed ? 0.7 : 1,
      })}
    >
      <Icon size={20} color={colors.ink[700]} strokeWidth={2} />
    </Pressable>
  );
}

export function Screen({
  children,
  scroll = true,
  className,
  padded = true,
  edges = ["top"],
  onBack,
  onClose,
}: {
  children: ReactNode;
  scroll?: boolean;
  className?: string;
  padded?: boolean;
  edges?: ("top" | "bottom" | "left" | "right")[];
  /** Renders a back chevron at the top-left. */
  onBack?: () => void;
  /** Renders a close cross at the top-right. */
  onClose?: () => void;
}) {
  const pad = padded ? 20 : 0;
  // Padded by hand rather than wrapped in `SafeAreaView`, because every screen
  // built on `Screen` (sign-in, onboarding) is presented as a native modal,
  // where the safe-area provider measures nothing and reports zero on iOS —
  // the header then draws underneath the status bar. See `useSafeInsets`.
  const insets = useSafeInsets();
  // Sits *above* the scroll view so it stays put while the content moves, and
  // clear of the safe-area edge — 4px under a Dynamic Island puts a control
  // right against the cutout.
  const bar =
    onBack || onClose ? (
      <View
        className="flex-row items-center justify-between"
        style={{ paddingHorizontal: pad || 20, paddingTop: 8, paddingBottom: 4 }}
      >
        {onBack ? (
          <TopControl icon={ChevronLeft} label="Go back" onPress={onBack} />
        ) : (
          <View style={{ width: touch.min }} />
        )}
        {onClose ? (
          <TopControl icon={X} label="Close" onPress={onClose} />
        ) : (
          <View style={{ width: touch.min }} />
        )}
      </View>
    ) : null;

  return (
    <View
      className="flex-1 bg-surface-50"
      style={{
        paddingTop: edges.includes("top") ? insets.top : 0,
        paddingBottom: edges.includes("bottom") ? insets.bottom : 0,
        paddingLeft: edges.includes("left") ? insets.left : 0,
        paddingRight: edges.includes("right") ? insets.right : 0,
      }}
    >
      {bar}
      {scroll ? (
        <ScrollView
          className={`flex-1 ${className ?? ""}`}
          contentContainerStyle={{ padding: pad, paddingTop: bar ? 4 : pad, paddingBottom: 48 }}
          showsVerticalScrollIndicator={false}
        >
          {children}
        </ScrollView>
      ) : (
        <View
          className={`flex-1 ${className ?? ""}`}
          style={{ padding: pad, paddingTop: bar ? 4 : pad }}
        >
          {children}
        </View>
      )}
    </View>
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

type Ramp = "brand" | "brandDeep" | "ai" | "ink" | "gold";

const RAMP_TINT: Record<Ramp, string> = {
  brand: colors.brand[700],
  brandDeep: colors.brand[800],
  ai: colors.ai[600],
  ink: colors.ink[900],
  gold: colors.gold[600],
};

/**
 * A saturated panel — the counterweight to a screen full of white cards.
 *
 * Used sparingly: the AI pitch, a 3D callout. If everything is a GradientPanel
 * then nothing is, so the rule is at most one per screenful.
 */
export function GradientPanel({
  children,
  ramp = "brand",
  className,
  radius: r = radius.xl,
  style,
}: {
  children: ReactNode;
  ramp?: Ramp;
  className?: string;
  radius?: number;
  style?: ViewProps["style"];
}) {
  return (
    // The outer view owns the glow: iOS clips a shadow on any view that also
    // clips its children, and the gradient needs clipping to keep its corners.
    <View style={[{ borderRadius: r, ...glow(RAMP_TINT[ramp], 2) }, style]}>
      <View className={className} style={{ borderRadius: r, overflow: "hidden" }}>
        <LinearGradient
          colors={gradient[ramp]}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={StyleSheet.absoluteFill}
        />
        {children}
      </View>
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

/**
 * Primary and AI actions are gradient-filled and cast a shadow tinted with
 * their own hue, so the one action that matters on a screen reads as lit
 * rather than as a coloured rectangle. Everything else stays flat — if the
 * secondary button glowed too, neither would lead.
 */
const BUTTON_RAMP: Partial<Record<ButtonVariant, Ramp>> = {
  primary: "brand",
  ai: "ai",
};
/**
 * Variant surfaces as **style objects, not classes**.
 *
 * Every control below needs `pressed` to compute its own opacity, which makes
 * `style` a function — and NativeWind's interop drops a function `style`
 * entirely when the same element also carries a `className` (it only knows how
 * to merge objects and arrays). That silently cost these controls their
 * height, padding and corner radius: buttons rendered as square slabs and
 * chips as rectangles. So the rule is one styling system per element — these
 * opt out of the interop (`cssInterop={false}`) and describe themselves in
 * full here.
 */
const SURFACE: Record<ButtonVariant, ViewStyle> = {
  primary: {},
  secondary: {
    backgroundColor: colors.surface[0],
    borderWidth: 1,
    borderColor: colors.surface[200],
  },
  ghost: { backgroundColor: "transparent" },
  ai: {},
  danger: { backgroundColor: colors.danger[600] },
  // translucent fill for use on dark surfaces — label stays white for contrast
  onDark: {
    backgroundColor: "rgba(255,255,255,0.15)",
    borderWidth: 1,
    borderColor: "rgba(255,255,255,0.25)",
  },
};
const LABEL: Record<ButtonVariant, string> = {
  primary: "text-white",
  secondary: "text-ink-800",
  ghost: "text-brand-700",
  ai: "text-white",
  danger: "text-white",
  onDark: "text-white",
};
const FG: Record<ButtonVariant, string> = {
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
  const ramp = BUTTON_RAMP[variant];

  return (
    // Wrapper carries the glow, the Pressable clips the gradient. Merging the
    // two loses the shadow on iOS, where clipping children clips the shadow.
    <View
      className={className}
      style={{
        alignSelf: fullWidth ? "stretch" : "flex-start",
        borderRadius: radius.md,
        ...(ramp && !inert ? glow(RAMP_TINT[ramp], 1) : {}),
      }}
    >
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
        cssInterop={false}
        // Opacity-only press feedback — never shifts layout bounds (pro-rules).
        style={({ pressed }) => ({
          flexDirection: "row",
          alignItems: "center",
          justifyContent: "center",
          gap: 8,
          height: s.h,
          paddingHorizontal: s.px,
          borderRadius: radius.md,
          opacity: inert ? 0.45 : pressOpacity(pressed, 0.82),
          overflow: "hidden",
          ...SURFACE[variant],
        })}
        accessibilityRole="button"
        accessibilityLabel={label}
        accessibilityState={{ disabled: inert, busy: loading }}
      >
        {ramp && (
          <LinearGradient
            colors={gradient[ramp]}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 1 }}
            style={StyleSheet.absoluteFill}
          />
        )}
        {loading ? (
          <ActivityIndicator size="small" color={FG[variant]} />
        ) : (
          <>
            {Icon && <Icon size={s.icon} color={FG[variant]} strokeWidth={2} />}
            <RNText className={`font-semibold ${s.text} ${LABEL[variant]}`}>{label}</RNText>
          </>
        )}
      </Pressable>
    </View>
  );
}

/** Square icon-only control. Always needs an accessible label. */
export function IconButton({
  icon: Icon,
  onPress,
  label,
  variant = "secondary",
  size = touch.min,
  disabled = false,
}: {
  icon: LucideIcon;
  onPress?: () => void;
  label: string;
  variant?: ButtonVariant;
  size?: number;
  disabled?: boolean;
}) {
  const ramp = BUTTON_RAMP[variant];
  return (
    <View
      style={{
        borderRadius: radius.md,
        ...(ramp && !disabled ? glow(RAMP_TINT[ramp], 1) : {}),
      }}
    >
      <Pressable
        onPress={onPress}
        disabled={disabled}
        cssInterop={false}
        style={({ pressed }) => ({
          width: size,
          height: size,
          alignItems: "center",
          justifyContent: "center",
          borderRadius: radius.md,
          overflow: "hidden",
          opacity: disabled ? 0.4 : pressed ? 0.75 : 1,
          ...SURFACE[variant],
        })}
        accessibilityRole="button"
        accessibilityLabel={label}
        accessibilityState={{ disabled }}
        hitSlop={8}
      >
        {ramp && (
          <LinearGradient
            colors={gradient[ramp]}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 1 }}
            style={StyleSheet.absoluteFill}
          />
        )}
        <Icon size={20} color={FG[variant]} strokeWidth={2} />
      </Pressable>
    </View>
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
    <View style={{ borderRadius: 999, ...(selected ? glow(colors.brand[700], 1) : {}) }}>
      <Pressable
        onPress={
          onPress &&
          (() => {
            haptics.select();
            onPress();
          })
        }
        android_ripple={ripple(selected ? "#FFFFFF" : colors.ink[900])}
        cssInterop={false}
        // 40pt tall + hitSlop clears the 44/48 minimum without visual bulk.
        style={({ pressed }) => ({
          flexDirection: "row",
          alignItems: "center",
          gap: 6,
          paddingHorizontal: 16,
          paddingVertical: 8,
          opacity: pressOpacity(pressed, 0.75),
          minHeight: 40,
          borderRadius: 999,
          overflow: "hidden",
          borderWidth: 1,
          borderColor: selected ? "transparent" : colors.surface[200],
          backgroundColor: selected ? "transparent" : colors.surface[0],
        })}
        accessibilityRole="button"
        accessibilityState={{ selected }}
        accessibilityLabel={label}
        hitSlop={6}
      >
        {selected && (
          <LinearGradient
            colors={gradient.brand}
            start={{ x: 0, y: 0 }}
            end={{ x: 1, y: 1 }}
            style={StyleSheet.absoluteFill}
          />
        )}
        {Icon && <Icon size={14} color={selected ? "#FFFFFF" : colors.ink[500]} strokeWidth={2} />}
        <RNText
          className={`text-sm ${selected ? "font-semibold text-white" : "font-sans text-ink-600"}`}
        >
          {label}
        </RNText>
      </Pressable>
    </View>
  );
}

/* ── Field ───────────────────────────────────────────────────────────────── */

/**
 * Labelled text input. Focus is a teal border rather than the platform
 * default, because a bare TextInput on a white card is invisible until you tap
 * it. The label sits above the field instead of doubling as the placeholder,
 * so it survives being filled in.
 */
export function Field({
  label,
  error,
  hint,
  icon: Icon,
  ...rest
}: TextInputProps & {
  label: string;
  error?: string | null;
  hint?: string;
  icon?: LucideIcon;
}) {
  const [focused, setFocused] = useState(false);
  const border = error
    ? colors.danger[500]
    : focused
      ? colors.brand[600]
      : colors.surface[200];

  return (
    <View>
      <RNText
        className="mb-1.5 font-semibold text-xs uppercase text-ink-500"
        style={{ letterSpacing: 0.8 }}
      >
        {label}
      </RNText>
      <View
        className="flex-row items-center gap-2.5 px-4"
        style={{
          height: touch.large,
          borderRadius: radius.md,
          borderWidth: 1.5,
          borderColor: border,
          backgroundColor: focused ? colors.surface[0] : colors.surface[50],
        }}
      >
        {Icon && (
          <Icon size={18} color={focused ? colors.brand[600] : colors.ink[400]} strokeWidth={2} />
        )}
        <TextInput
          {...rest}
          onFocus={(e) => {
            setFocused(true);
            rest.onFocus?.(e);
          }}
          onBlur={(e) => {
            setFocused(false);
            rest.onBlur?.(e);
          }}
          placeholderTextColor={colors.ink[400]}
          accessibilityLabel={label}
          className="h-full flex-1 font-sans text-base text-ink-900"
        />
      </View>
      {/* Helper text sits with the field, never only at the top of the form. */}
      {error ? (
        <RNText className="mt-1.5 font-sans text-xs text-danger-600">{error}</RNText>
      ) : hint ? (
        <RNText className="mt-1.5 font-sans text-xs text-ink-400">{hint}</RNText>
      ) : null}
    </View>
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
/** The glyph has to match the label, not default to grey on a coloured chip. */
const BADGE_ICON: Record<Tone, string> = {
  neutral: colors.ink[500],
  success: colors.success[700],
  warning: colors.warning[700],
  danger: colors.danger[700],
  brand: colors.brand[700],
  ai: colors.ai[700],
  gold: colors.gold[700],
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
      {Icon && <Icon size={11} strokeWidth={2.5} color={BADGE_ICON[tone]} />}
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
