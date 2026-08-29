import { gradient } from "@re/shared";

import { isAndroid } from "./platform";

/**
 * Derived visual tokens — gradients, tinted glows, chrome geometry.
 *
 * Every value here is *composed* from `@re/shared` colours; nothing introduces
 * a hex the portal doesn't also use. Both apps now follow the same rule —
 * saturated chrome (masthead / sidebar, nav capsule, primary actions) framing
 * quiet white documents (cards, tables) — so the two read as one product.
 *
 * Only the chrome's *shape* differs, because the device does: mobile puts it
 * along the bottom as a floating pill bar, the portal runs it down the left as
 * a fixed rail. The ramps, the filled active capsule and the violet-means-AI
 * rule are identical in both.
 */

/**
 * The gradient ramps now live in `@re/shared` (`tokens.ts`) — the portal
 * sidebar renders the same `brandDeep` surface as this app's masthead, so the
 * pair of stops has to be defined once. Re-exported here so every existing
 * `import { gradient } from "../lib/theme"` keeps working.
 */
export { gradient };

/** Bottom-up scrim: keeps a price plate legible over any photograph. */
export const photoScrim = ["rgba(11,18,32,0)", "rgba(11,18,32,0.78)"] as const;

/**
 * Elevation tinted by the surface casting it. A teal button dropping a grey
 * shadow reads as pasted on; a teal-tinted one reads as lit.
 *
 * Android can't tint elevation, so it falls back to plain elevation — the
 * depth ordering survives even though the hue doesn't.
 */
export function glow(tint: string, level: 1 | 2 | 3 = 2) {
  if (isAndroid) return { elevation: level * 3 };
  return {
    1: { shadowColor: tint, shadowOpacity: 0.2, shadowRadius: 10, shadowOffset: { width: 0, height: 4 } },
    2: { shadowColor: tint, shadowOpacity: 0.26, shadowRadius: 20, shadowOffset: { width: 0, height: 8 } },
    3: { shadowColor: tint, shadowOpacity: 0.32, shadowRadius: 32, shadowOffset: { width: 0, height: 14 } },
  }[level];
}

/**
 * Floating tab bar geometry.
 *
 * The bar renders in normal flow (not absolutely positioned) — the navigator
 * still reserves its height, so no screen has to hand-pad its list to avoid
 * scrolling content under it. The "floating" read comes from the margins and
 * the pill, not from overlaying the content.
 */
export const tabBarLayout = {
  /** Height of the white pill itself. */
  pill: 64,
  /** Breathing room above the pill and below it, before the safe area. */
  gap: 8,
  /** Side margin — the bar is a pill, not a full-bleed band. */
  margin: 14,
  /** Floor for the bottom gap on devices without a home indicator. */
  minBottom: 10,
} as const;

/** What a keyboard has to clear on a tab screen (iOS `keyboardVerticalOffset`). */
export function tabBarHeight(safeBottom: number): number {
  const { pill, gap, minBottom } = tabBarLayout;
  return pill + gap + Math.max(safeBottom, minBottom);
}

/** Corner radius of the home masthead where it meets the scrolling content. */
export const MASTHEAD_RADIUS = 28;
