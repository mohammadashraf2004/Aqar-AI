import Constants from "expo-constants";
import { useSafeAreaInsets, type EdgeInsets } from "react-native-safe-area-context";

/**
 * Safe-area insets that survive a native modal.
 *
 * `react-native-screens` presents `fullScreenModal` / `formSheet` screens in
 * their own native container, which the root `SafeAreaProvider` does not
 * measure — so inside those screens `useSafeAreaInsets()` (and `SafeAreaView`,
 * which reads the same source) reports **zero** on iOS. The voice screen's
 * header was drawn underneath the status bar because of it: the close button
 * landed on top of the battery icon.
 *
 * `Constants.statusBarHeight` comes from the platform rather than from the
 * React view tree, so it is right in exactly the case the provider is wrong.
 * Taking the larger of the two is correct either way — when the provider works
 * it already reports at least the status bar height, and on a notched device it
 * reports more, which wins.
 *
 * Use this instead of `SafeAreaView` on any screen the navigator presents as a
 * modal. Ordinary tab screens can keep `SafeAreaView`; they are inside the
 * measured tree.
 */
export function useSafeInsets(): EdgeInsets {
  const insets = useSafeAreaInsets();
  return {
    top: Math.max(insets.top, Constants.statusBarHeight ?? 0),
    bottom: insets.bottom,
    left: insets.left,
    right: insets.right,
  };
}
