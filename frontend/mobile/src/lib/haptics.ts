import * as Haptics from "expo-haptics";

import { isNative } from "./platform";

/**
 * Haptic vocabulary. Touch feedback is part of a native UI's texture — but it
 * must stay *meaningful*, not decorative, or it becomes noise the user disables.
 *
 * Every call is a no-op on web, so call sites never need a platform check.
 */
export const haptic = {
  /** Moving through a set: tab change, chip toggle, carousel page. */
  select() {
    if (isNative) void Haptics.selectionAsync();
  },
  /** A committed action: save, send, apply filters. */
  tap() {
    if (isNative) void Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
  },
  /** A weightier commit: opening 3D, starting a voice session. */
  press() {
    if (isNative) void Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
  },
  /** Request succeeded — viewing booked, lead sent. */
  success() {
    if (isNative) void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
  },
  /** Validation rejected or a request failed. */
  error() {
    if (isNative) void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Error);
  },
};
