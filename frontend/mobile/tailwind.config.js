/** @type {import('tailwindcss').Config} */
// Mirrors ../shared/src/tokens.ts (canonical source). Keep the two in sync —
// NativeWind can't consume the TS module directly at config time.
module.exports = {
  content: ["./app/**/*.{ts,tsx}", "./src/**/*.{ts,tsx}"],
  presets: [require("nativewind/preset")],
  // `class` (not the default `media`) — silences NativeWind's web
  // "Cannot manually set color scheme" error; app palette is light-only.
  darkMode: "class",
  theme: {
    extend: {
      colors: {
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
        accent: {
          50: "#F0F9FF",
          100: "#E0F2FE",
          500: "#0EA5E9",
          600: "#0284C7",
          700: "#0369A1",
          900: "#0C4A6E",
        },
        ai: {
          50: "#F5F3FF",
          100: "#EDE9FE",
          300: "#C4B5FD",
          500: "#8B5CF6",
          600: "#7C3AED",
          700: "#6D28D9",
        },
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
      },
      borderRadius: {
        xs: "6px",
        sm: "10px",
        md: "14px",
        lg: "18px",
        xl: "24px",
        "2xl": "32px",
        pill: "999px",
      },
      fontFamily: {
        sans: ["Rubik_400Regular", "System"],
        medium: ["Rubik_500Medium", "System"],
        semibold: ["Rubik_600SemiBold", "System"],
        bold: ["Rubik_700Bold", "System"],
      },
      fontSize: {
        xs: ["12px", { lineHeight: "18px" }],
        sm: ["14px", { lineHeight: "21px" }],
        base: ["16px", { lineHeight: "24px" }],
        lg: ["18px", { lineHeight: "26px" }],
        xl: ["20px", { lineHeight: "28px" }],
        "2xl": ["24px", { lineHeight: "31px" }],
        "3xl": ["30px", { lineHeight: "36px" }],
        "4xl": ["36px", { lineHeight: "42px" }],
      },
    },
  },
  plugins: [],
};
