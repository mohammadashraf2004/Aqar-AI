const url = process.env.EXPO_PUBLIC_API_URL ?? "http://localhost:5000";

export const env = {
  apiUrl: url.replace(/\/+$/, ""),
} as const;
