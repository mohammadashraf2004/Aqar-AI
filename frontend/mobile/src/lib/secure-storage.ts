import * as SecureStore from "expo-secure-store";
import { Platform } from "react-native";

/**
 * Token storage. Native uses the OS keystore (`expo-secure-store`); web falls
 * back to `localStorage` because `expo-secure-store`'s web build is incomplete
 * (no `getValueWithKeyAsync`). Web tokens are dev-convenience only.
 */
export const secureStorage = {
  async getItem(key: string): Promise<string | null> {
    if (Platform.OS === "web") {
      try {
        return globalThis.localStorage?.getItem(key) ?? null;
      } catch {
        return null;
      }
    }
    return SecureStore.getItemAsync(key);
  },

  async setItem(key: string, value: string): Promise<void> {
    if (Platform.OS === "web") {
      try {
        globalThis.localStorage?.setItem(key, value);
      } catch {
        /* private mode / disabled storage */
      }
      return;
    }
    await SecureStore.setItemAsync(key, value);
  },

  async removeItem(key: string): Promise<void> {
    if (Platform.OS === "web") {
      try {
        globalThis.localStorage?.removeItem(key);
      } catch {
        /* noop */
      }
      return;
    }
    await SecureStore.deleteItemAsync(key);
  },
};
