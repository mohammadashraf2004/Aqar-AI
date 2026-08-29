import BottomSheet, {
  BottomSheetBackdrop,
  type BottomSheetBackdropProps,
  BottomSheetScrollView,
  BottomSheetView,
} from "@gorhom/bottom-sheet";
import { type LucideIcon } from "lucide-react-native";
import {
  forwardRef,
  useCallback,
  useImperativeHandle,
  useMemo,
  useRef,
  type ReactNode,
} from "react";
import {
  Pressable,
  RefreshControl,
  Text as RNText,
  View,
  type ViewStyle,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { colors } from "@re/shared";

import { haptic } from "../lib/haptics";
import { elevation, hitSlopFor, isAndroid, pressOpacity, ripple } from "../lib/platform";
import { Text } from "./ui";

/* ── Touchable ───────────────────────────────────────────────────────────────
 * One primitive for every tappable surface. Android gets a bounded material
 * ripple, iOS dims — the two platforms' users expect different things and a
 * shared "opacity everywhere" compromise feels wrong on both.
 */

export function Touchable({
  children,
  onPress,
  onLongPress,
  disabled,
  style,
  feedback = "tap",
  rippleColor,
  borderless = false,
  accessibilityLabel,
  accessibilityRole = "button",
  accessibilityState,
  hitSlopFrom,
}: {
  children: ReactNode;
  onPress?: () => void;
  onLongPress?: () => void;
  disabled?: boolean;
  /**
   * Style by value, always. There is deliberately no `className` here: this
   * component must read `pressed`, which makes `style` a function, and
   * NativeWind's interop drops a function `style` outright when the element
   * also carries a `className`. Mixing the two silently deleted backgrounds
   * and radii across the app (the segmented control's selected pill, the home
   * search field, the voice orb).
   */
  style?: ViewStyle;
  /** Which haptic fires on press. `none` for high-frequency surfaces. */
  feedback?: "none" | "select" | "tap" | "press";
  rippleColor?: string;
  borderless?: boolean;
  accessibilityLabel?: string;
  accessibilityRole?: "button" | "link" | "tab" | "checkbox";
  accessibilityState?: { selected?: boolean; disabled?: boolean; checked?: boolean };
  hitSlopFrom?: number;
}) {
  return (
    <Pressable
      onPress={
        onPress &&
        (() => {
          if (feedback !== "none") haptic[feedback === "select" ? "select" : feedback]();
          onPress();
        })
      }
      onLongPress={onLongPress}
      disabled={disabled}
      android_ripple={ripple(rippleColor, borderless)}
      hitSlop={hitSlopFrom ? hitSlopFor(hitSlopFrom) : undefined}
      cssInterop={false}
      style={({ pressed }) => [
        style,
        { opacity: disabled ? 0.45 : pressOpacity(pressed) },
      ]}
      accessibilityRole={accessibilityRole}
      accessibilityLabel={accessibilityLabel}
      accessibilityState={{ disabled, ...accessibilityState }}
    >
      {children}
    </Pressable>
  );
}

/* ── Sheet ───────────────────────────────────────────────────────────────────
 * Native bottom sheet — the mobile answer to a desktop side panel or dropdown.
 * Drag-to-dismiss, backdrop tap, snap points.
 */

export interface SheetHandle {
  open: () => void;
  close: () => void;
}

export const Sheet = forwardRef<
  SheetHandle,
  {
    children: ReactNode;
    /** Percent-of-screen snap points, smallest first. */
    snapPoints?: string[];
    title?: string;
    footer?: ReactNode;
    scrollable?: boolean;
    onClose?: () => void;
  }
>(function Sheet(
  { children, snapPoints = ["60%"], title, footer, scrollable = true, onClose },
  ref,
) {
  const sheet = useRef<BottomSheet>(null);
  const insets = useSafeAreaInsets();
  const points = useMemo(() => snapPoints, [snapPoints]);

  useImperativeHandle(ref, () => ({
    open: () => sheet.current?.snapToIndex(0),
    close: () => sheet.current?.close(),
  }));

  const backdrop = useCallback(
    (props: BottomSheetBackdropProps) => (
      <BottomSheetBackdrop
        {...props}
        appearsOnIndex={0}
        disappearsOnIndex={-1}
        opacity={0.45}
        pressBehavior="close"
      />
    ),
    [],
  );

  const Body = scrollable ? BottomSheetScrollView : BottomSheetView;

  return (
    <BottomSheet
      ref={sheet}
      index={-1}
      snapPoints={points}
      enablePanDownToClose
      backdropComponent={backdrop}
      onClose={onClose}
      handleIndicatorStyle={{ backgroundColor: colors.surface[300], width: 40, height: 4 }}
      backgroundStyle={{
        backgroundColor: colors.surface[0],
        borderTopLeftRadius: 24,
        borderTopRightRadius: 24,
      }}
      style={elevation(3) as ViewStyle}
    >
      {title && (
        <View className="border-b border-surface-200 px-5 pb-3">
          <RNText className="font-semibold text-lg text-ink-900">{title}</RNText>
        </View>
      )}
      <Body
        className="px-5"
        contentContainerStyle={
          scrollable ? { paddingTop: 16, paddingBottom: 24 } : undefined
        }
        style={!scrollable ? { paddingTop: 16, paddingBottom: 24 } : undefined}
      >
        {children}
      </Body>
      {footer && (
        <View
          className="border-t border-surface-200 bg-surface-0 px-5 pt-3"
          style={{ paddingBottom: insets.bottom + 12 }}
        >
          {footer}
        </View>
      )}
    </BottomSheet>
  );
});

/* ── Pull to refresh ─────────────────────────────────────────────────────── */

export function refreshControl(refreshing: boolean, onRefresh: () => void) {
  return (
    <RefreshControl
      refreshing={refreshing}
      onRefresh={() => {
        haptic.tap();
        onRefresh();
      }}
      tintColor={colors.brand[700]}
      colors={[colors.brand[700]]}
      progressBackgroundColor={colors.surface[0]}
    />
  );
}

/* ── Segmented control ───────────────────────────────────────────────────────
 * iOS-native pattern for 2–4 exclusive options. Beats a dropdown on mobile:
 * every option is visible and one tap away.
 */

export function Segmented<T extends string>({
  options,
  value,
  onChange,
}: {
  options: { value: T; label: string }[];
  value: T;
  onChange: (v: T) => void;
}) {
  return (
    <View
      className="flex-row rounded-md bg-surface-100 p-1"
      accessibilityRole="tablist"
    >
      {options.map((o) => {
        const active = o.value === value;
        return (
          <Touchable
            key={o.value}
            feedback="select"
            onPress={() => onChange(o.value)}
            accessibilityRole="tab"
            accessibilityState={{ selected: active }}
            accessibilityLabel={o.label}
            borderless
            style={{
              flex: 1,
              borderRadius: 10,
              paddingVertical: 9,
              backgroundColor: active ? colors.surface[0] : "transparent",
              ...(active && !isAndroid ? elevation(1) : {}),
            }}
          >
            <RNText
              className={`text-center text-sm ${
                active ? "font-semibold text-ink-900" : "font-sans text-ink-500"
              }`}
            >
              {o.label}
            </RNText>
          </Touchable>
        );
      })}
    </View>
  );
}

/* ── Grouped list rows ───────────────────────────────────────────────────────
 * The iOS Settings / Android Preferences idiom: a titled group of full-bleed
 * rows with hairline separators. Replaces the web "card with label:value".
 */

export function ListGroup({ title, children }: { title?: string; children: ReactNode }) {
  return (
    <View>
      {title && (
        <RNText
          className="mb-2 px-1 font-semibold text-xs uppercase text-ink-400"
          style={{ letterSpacing: 1.2 }}
        >
          {title}
        </RNText>
      )}
      <View className="overflow-hidden rounded-lg border border-surface-200 bg-surface-0">
        {children}
      </View>
    </View>
  );
}

export function ListRow({
  icon: Icon,
  label,
  value,
  onPress,
  accessory,
  destructive = false,
  last = false,
}: {
  icon?: LucideIcon;
  label: string;
  value?: string;
  onPress?: () => void;
  accessory?: ReactNode;
  destructive?: boolean;
  last?: boolean;
}) {
  const body = (
    <View
      className={`min-h-[52px] flex-row items-center gap-3 px-4 py-3 ${
        last ? "" : "border-b border-surface-100"
      }`}
    >
      {Icon && (
        <Icon
          size={18}
          strokeWidth={2}
          color={destructive ? colors.danger[600] : colors.ink[400]}
        />
      )}
      <Text
        className={`flex-1 text-base ${destructive ? "text-danger-600" : "text-ink-800"}`}
      >
        {label}
      </Text>
      {value && (
        <Text className="max-w-[55%] text-right text-sm text-ink-500" numberOfLines={1}>
          {value}
        </Text>
      )}
      {accessory}
    </View>
  );

  if (!onPress) return body;
  return (
    <Touchable onPress={onPress} accessibilityLabel={label} feedback="tap">
      {body}
    </Touchable>
  );
}
