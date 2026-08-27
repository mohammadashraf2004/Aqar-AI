import type { Config } from "tailwindcss";

export default {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { 900: "#0B0F14", 800: "#12181F", 700: "#1C2530", 500: "#4A5563", 400: "#6B7685", 300: "#9AA4B2" },
        surface: { 0: "#FFFFFF", 50: "#F7F8FA", 100: "#EFF1F5", 200: "#E3E7EE" },
        brand: { 50: "#ECFDF5", 100: "#D1FAE5", 500: "#0E9F6E", 600: "#057A55", 700: "#046C4E", 900: "#014737" },
        ai: { 500: "#7C5CFC", 600: "#6D4AF2" },
        success: "#0E9F6E", warning: "#D97706", danger: "#DC2626",
      },
      borderRadius: { xl: "16px" },
    },
  },
  plugins: [],
} satisfies Config;
