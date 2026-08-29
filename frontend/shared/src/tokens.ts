/**
 * Design tokens — the single source of visual truth for both apps.
 *
 * Direction (derived from a ui-ux-pro-max design-system query for
 * "real estate property marketplace premium trust"):
 *   • Trust teal primary + professional blue accent — the evidence-backed
 *     real-estate palette. Emerald read as "eco/finance"; teal reads as property.
 *   • Rubik for type: one variable family covering BOTH Latin and Arabic, so
 *     an RTL switch never changes the typographic voice. (The tool suggested
 *     Cinzel/Josefin — rejected: no Arabic glyphs, fatal for an Egyptian app.)
 *   • Layered elevation instead of glassmorphism — blur costs GPU on RN lists
 *     and hurts contrast in the data-dense portal.
 *
 * Tailwind configs in both apps import from here. Never hardcode a hex in a
 * component (pro-rules: "Token-driven theming").
 */

export const colors = {
  /** Neutral text + structure. Slate-cool to sit under teal without muddying. */
  ink: {
    900: "#0B1220",
    800: "#111C2E",
    700: "#1E293B",
    600: "#334155",
    500: "#475569",
    400: "#64748B",
    300: "#94A3B8",
    200: "#CBD5E1",
  },
  surface: {
    0: "#FFFFFF",
    50: "#F8FAFC",
    100: "#F1F5F9",
    200: "#E2E8F0",
    300: "#CBD5E1",
  },
  /** Trust teal — primary brand, navigation, primary CTAs. */
  brand: {
    50: "#F0FDFA",
    100: "#CCFBF1",
    200: "#99F6E4",
    300: "#5EEAD4",
    400: "#2DD4BF",
    500: "#14B8A6",
    600: "#0D9488",
    700: "#0F766E",
    800: "#115E59",
    900: "#134E4A",
  },
  /** Professional blue — secondary actions, links, informational accents. */
  accent: {
    50: "#F0F9FF",
    100: "#E0F2FE",
    500: "#0EA5E9",
    600: "#0284C7",
    700: "#0369A1",
    900: "#0C4A6E",
  },
  /**
   * Deep navy — the assistant, chat and voice surfaces. Deliberately distinct
   * from `brand` (teal) and from `accent` (sky blue): navy is darker and far
   * less saturated than either, so an AI surface still announces itself
   * without a third hue competing for attention.
   *
   * This replaced violet. Violet separated cleanly but sat outside the rest of
   * the palette — it read as a sticker on the product rather than part of it,
   * and paired badly with the warm gold on premium listings.
   */
  ai: {
    50: "#EEF3FB",
    100: "#D8E4F4",
    300: "#8FAEDC",
    500: "#2C5FA8",
    600: "#1E4785",
    700: "#15315C",
  },
  /** Warm gold — verified badges, premium/featured listings. */
  gold: {
    50: "#FFFBEB",
    100: "#FEF3C7",
    500: "#F59E0B",
    600: "#D97706",
    700: "#B45309",
  },
  success: { 50: "#ECFDF5", 500: "#10B981", 600: "#059669", 700: "#047857" },
  warning: { 50: "#FFFBEB", 500: "#F59E0B", 600: "#D97706", 700: "#B45309" },
  danger: { 50: "#FEF2F2", 500: "#EF4444", 600: "#DC2626", 700: "#B91C1C" },
  info: { 50: "#F0F9FF", 500: "#0EA5E9", 600: "#0284C7", 700: "#0369A1" },
} as const;

/** 4/8pt rhythm (pro-rules: "8dp spacing rhythm"). */
export const spacing = {
  px: 1,
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
  "2xl": 32,
  "3xl": 48,
  "4xl": 64,
} as const;

export const radius = {
  xs: 6,
  sm: 10,
  md: 14,
  lg: 18,
  xl: 24,
  "2xl": 32,
  pill: 999,
} as const;

export const typography = {
  family: {
    /** Rubik covers latin + arabic subsets — one voice in both directions. */
    sans: "Rubik, -apple-system, Segoe UI, Roboto, sans-serif",
    arabic: "Rubik, Cairo, Tajawal, sans-serif",
  },
  /** Modular scale, 12→44 (pro-rules: "consistent modular scale"). */
  size: {
    xs: 12,
    sm: 14,
    base: 16,
    lg: 18,
    xl: 20,
    "2xl": 24,
    "3xl": 30,
    "4xl": 36,
    display: 44,
  },
  /** Body never below 1.5 (accessibility). Headings tighten as they grow. */
  leading: { tight: 1.15, snug: 1.3, normal: 1.5, relaxed: 1.65 },
  weight: { regular: "400", medium: "500", semibold: "600", bold: "700" },
  tracking: { tight: -0.4, normal: 0, wide: 0.4, wider: 1.2 },
} as const;

/** Layered elevation — the depth cue, replacing backdrop blur. */
export const shadow = {
  xs: "0 1px 2px rgba(11,18,32,0.05)",
  sm: "0 2px 8px rgba(11,18,32,0.06)",
  md: "0 6px 20px rgba(11,18,32,0.08)",
  lg: "0 16px 40px rgba(11,18,32,0.12)",
  brand: "0 8px 24px rgba(15,118,110,0.24)",
  ai: "0 8px 28px rgba(30,71,133,0.30)",
} as const;

/**
 * Two-stop gradient ramps — the shared identity, dark stop first so white text
 * always sits on the strong end.
 *
 * Canonical here rather than in either app, because both now render them: the
 * mobile masthead / tab capsule and the portal sidebar are the same surface
 * viewed on two devices. Mobile feeds the tuple straight to `LinearGradient`;
 * the portal mirrors the pair into `backgroundImage` in its Tailwind config.
 *
 * The colour code is load-bearing: teal is the product, **navy always means
 * "this is the AI"**. Never spend navy on ordinary chrome.
 */
export const gradient = {
  /** Primary chrome: primary buttons, active nav capsule, selected chips. */
  brand: [colors.brand[800], colors.brand[600]],
  /** Deeper ramp for large fills, where the light stop would go washy. */
  brandDeep: [colors.brand[900], colors.brand[700]],
  /**
   * Assistant surfaces only — deep navy running into the brand teal.
   *
   * The blend is the point: the assistant is part of this product, not a
   * bolted-on chatbot, so its ramp ends on the same teal the rest of the app
   * is built from. It stays legible against `brand` because it *starts* navy
   * and lands on the brighter `brand-500` rather than `brand-600`, so the two
   * capsules in the tab bar never read as the same object.
   */
  ai: [colors.ai[700], colors.brand[500]],
  /** Neutral dark — 3D viewer chrome, dark cards. */
  ink: [colors.ink[900], colors.ink[700]],
  /** Verified / premium inventory. */
  gold: [colors.gold[600], colors.gold[500]],
} as const satisfies Record<string, readonly [string, string]>;

/**
 * Motion tokens — duration chosen by distance/complexity, never one value
 * everywhere (pro-rules: "Animation timing"). Honour reduced-motion at use.
 */
export const motion = {
  duration: { instant: 100, fast: 160, base: 220, slow: 320, deliberate: 480 },
  easing: {
    standard: "cubic-bezier(0.2, 0, 0, 1)",
    decelerate: "cubic-bezier(0, 0, 0, 1)",
    accelerate: "cubic-bezier(0.3, 0, 1, 1)",
    spring: "cubic-bezier(0.34, 1.56, 0.64, 1)",
  },
} as const;

/** Minimum hit areas — iOS 44pt / Android 48dp (pro-rules). */
export const touch = { min: 44, comfortable: 48, large: 56 } as const;

export const iconSize = { xs: 14, sm: 16, md: 20, lg: 24, xl: 28, "2xl": 40 } as const;

/** Unit availability → semantic tone. Never encode meaning in colour alone. */
export const statusTone: Record<string, "success" | "warning" | "neutral" | "danger"> = {
  available: "success",
  reserved: "warning",
  sold: "neutral",
  unavailable: "danger",
  hidden: "neutral",
};

export const statusColor: Record<string, string> = {
  available: colors.success[600],
  reserved: colors.warning[600],
  sold: colors.ink[400],
  unavailable: colors.danger[600],
  hidden: colors.ink[300],
};

export const tokens = {
  colors,
  gradient,
  radius,
  spacing,
  typography,
  shadow,
  motion,
  touch,
  iconSize,
  statusColor,
  statusTone,
};
export type Tokens = typeof tokens;
