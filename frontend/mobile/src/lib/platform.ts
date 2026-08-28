import { Platform } from "react-native";

import { colors } from "@re/shared";

export const isIOS = Platform.OS === "ios";
export const isAndroid = Platform.OS === "android";
export const isWeb = Platform.OS === "web";
/** True on a real device build — gates APIs that no-op or throw on web. */
export const isNative = isIOS || isAndroid;

/**
 * Platform-correct press feedback.
 *
 * Android uses a material ripple bounded to the surface; iOS dims. Never use
 * a transform for press feedback — it shifts layout bounds and reads as jitter.
 */
export function ripple(color: string = colors.ink[900], borderless = false) {
  return isAndroid ? { color: `${color}14`, borderless, foreground: true } : undefined;
}

/** iOS dims on press; Android already has the ripple, so it stays opaque. */
export function pressOpacity(pressed: boolean, dim = 0.85): number {
  if (isAndroid) return 1;
  return pressed ? dim : 1;
}

/**
 * Stack transition per platform. iOS slides horizontally with an
 * interactive back-swipe; Android fades up (Material shared-axis Z).
 */
export const stackAnimation = isIOS ? "slide_from_right" : "fade_from_bottom";

/**
 * Modal presentation. iOS gets a detented sheet that keeps the parent visible;
 * Android has no equivalent, so it goes full screen.
 */
export const sheetPresentation = isIOS ? "formSheet" : "fullScreenModal";

/**
 * Tab bar chrome. Heights are the platform minimums *plus* room for a label —
 * Material bottom navigation is 80dp with labels, and iOS needs the home
 * indicator inset on top of its 49pt bar.
 */
export const tabBar = {
  height: isIOS ? 88 : 80,
  paddingTop: 10,
  paddingBottom: isIOS ? 30 : 14,
  borderTopWidth: isAndroid ? 0 : 1,
  elevation: isAndroid ? 8 : 0,
};

/** Elevation that reads correctly on both platforms. */
export function elevation(level: 1 | 2 | 3) {
  const ios = {
    1: { shadowColor: "#0B1220", shadowOpacity: 0.06, shadowRadius: 8, shadowOffset: { width: 0, height: 2 } },
    2: { shadowColor: "#0B1220", shadowOpacity: 0.09, shadowRadius: 20, shadowOffset: { width: 0, height: 6 } },
    3: { shadowColor: "#0B1220", shadowOpacity: 0.14, shadowRadius: 36, shadowOffset: { width: 0, height: 14 } },
  }[level];
  return isAndroid ? { elevation: level * 3 } : ios;
}

/** Hit-slop that lifts a small glyph to the platform minimum target. */
export function hitSlopFor(visualSize: number) {
  const min = isIOS ? 44 : 48;
  const pad = Math.max(0, Math.round((min - visualSize) / 2));
  return { top: pad, bottom: pad, left: pad, right: pad };
}
