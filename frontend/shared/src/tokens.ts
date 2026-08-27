/**
 * Design tokens — the single source of visual truth for both apps.
 * Premium, minimal, AI-first (spec §3, §57). Tailwind configs import these.
 */
export const colors = {
  // near-black ink, warm off-white surfaces
  ink: {
    900: "#0B0F14",
    800: "#12181F",
    700: "#1C2530",
    500: "#4A5563",
    400: "#6B7685",
    300: "#9AA4B2",
  },
  surface: {
    0: "#FFFFFF",
    50: "#F7F8FA",
    100: "#EFF1F5",
    200: "#E3E7EE",
  },
  // deep emerald — trust, real estate, not the usual blue
  brand: {
    50: "#ECFDF5",
    100: "#D1FAE5",
    300: "#6EE7B7",
    500: "#0E9F6E",
    600: "#057A55",
    700: "#046C4E",
    900: "#014737",
  },
  // AI accent — restrained violet for the assistant surface only
  ai: {
    50: "#F5F3FF",
    500: "#7C5CFC",
    600: "#6D4AF2",
  },
  success: "#0E9F6E",
  warning: "#D97706",
  danger: "#DC2626",
  info: "#2563EB",
} as const;

export const radius = {
  sm: 8,
  md: 12,
  lg: 16,
  xl: 22,
  pill: 999,
} as const;

export const spacing = {
  xs: 4,
  sm: 8,
  md: 12,
  lg: 16,
  xl: 24,
  "2xl": 32,
  "3xl": 48,
} as const;

export const typography = {
  family: {
    sans: "Inter, -apple-system, Segoe UI, Roboto, sans-serif",
    // Arabic
    arabic: "Cairo, Tajawal, Inter, sans-serif",
  },
  size: {
    xs: 12,
    sm: 14,
    base: 16,
    lg: 18,
    xl: 22,
    "2xl": 28,
    "3xl": 34,
    display: 44,
  },
  weight: { regular: "400", medium: "500", semibold: "600", bold: "700" },
} as const;

export const shadow = {
  sm: "0 1px 2px rgba(11,15,20,0.06)",
  md: "0 4px 16px rgba(11,15,20,0.08)",
  lg: "0 12px 40px rgba(11,15,20,0.12)",
} as const;

export const statusColor: Record<string, string> = {
  available: colors.success,
  reserved: colors.warning,
  sold: colors.ink[400],
  unavailable: colors.danger,
  hidden: colors.ink[300],
};

export const tokens = { colors, radius, spacing, typography, shadow, statusColor };
export type Tokens = typeof tokens;
