import type { Config } from "tailwindcss";

// Mirrors ../shared/src/tokens.ts (canonical source).
export default {
  content: ["./src/**/*.{ts,tsx}"],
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
      // Mirrors `gradient` in ../shared/src/tokens.ts. Same two stops the
      // mobile masthead and tab capsule use — 135° so the ramp runs the same
      // top-left → bottom-right direction as LinearGradient's {0,0}→{1,1}.
      backgroundImage: {
        brand: "linear-gradient(135deg, #115E59 0%, #0D9488 100%)",
        "brand-deep": "linear-gradient(135deg, #134E4A 0%, #0F766E 100%)",
        ai: "linear-gradient(135deg, #6D28D9 0%, #8B5CF6 100%)",
        ink: "linear-gradient(135deg, #0B1220 0%, #1E293B 100%)",
        gold: "linear-gradient(135deg, #D97706 0%, #F59E0B 100%)",
      },
      fontFamily: {
        sans: ["var(--font-rubik)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        xs: "0 1px 2px rgba(11,18,32,0.05)",
        sm: "0 2px 8px rgba(11,18,32,0.06)",
        md: "0 6px 20px rgba(11,18,32,0.08)",
        lg: "0 16px 40px rgba(11,18,32,0.12)",
        // Elevation tinted by the surface casting it — a teal button dropping a
        // grey shadow reads as pasted on, a teal-tinted one reads as lit. This
        // is the web equivalent of mobile's `glow()`.
        brand: "0 8px 24px rgba(15,118,110,0.24)",
        ai: "0 8px 28px rgba(124,58,237,0.28)",
      },
      transitionTimingFunction: {
        standard: "cubic-bezier(0.2, 0, 0, 1)",
      },
    },
  },
  plugins: [],
} satisfies Config;
