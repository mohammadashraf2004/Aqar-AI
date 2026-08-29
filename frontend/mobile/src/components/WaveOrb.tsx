import { useCallback, useEffect } from "react";
import { StyleSheet, View } from "react-native";
import Animated, {
  Easing,
  useAnimatedProps,
  useReducedMotion,
  useSharedValue,
  withRepeat,
  withTiming,
  type SharedValue,
} from "react-native-reanimated";
import Svg, { Defs, LinearGradient, Path, Stop } from "react-native-svg";

const AnimatedPath = Animated.createAnimatedComponent(Path);

/**
 * The voice orb: a blob whose rim undulates with the actual audio level.
 *
 * A circle that only scales reads as a progress spinner — it tells you
 * something is happening but not that it is *listening to you*. A rim that
 * ripples when you speak and settles when you stop is the one piece of
 * feedback on this screen that proves the microphone is really open, and it is
 * legible from across a room, which matters because voice is used hands-free.
 *
 * The whole path is rebuilt every frame on the UI thread inside a worklet.
 * Doing it in React would mean a `setState` per frame, and the orb would stutter
 * exactly when the user is talking — the moment it most needs to look alive.
 */

/** Rim sample count. Enough that the spline reads as a curve, few enough to be cheap. */
const POINTS = 20;
const TAU = Math.PI * 2;

/** One decimal is well under a pixel here, and far cheaper than `toFixed`. */
function round1(v: number): number {
  "worklet";
  return Math.round(v * 10) / 10;
}

/**
 * A closed blob path.
 *
 * The rim is a circle whose radius is modulated by three sine harmonics
 * turning at different speeds, so the crests drift around it instead of
 * pulsing in place. `amp` scales all three, which is what ties the shape to
 * the microphone.
 *
 * The samples are joined with a Catmull-Rom spline converted to cubic Béziers
 * rather than straight lines — 20 line segments around a 150pt circle would
 * show visible faceting, and "smooth" is the whole point.
 *
 * Exported (and pure) so its behaviour can be tested without a renderer.
 */
export function blobPath(
  cx: number,
  cy: number,
  radius: number,
  amp: number,
  t: number,
): string {
  "worklet";
  const xs: number[] = [];
  const ys: number[] = [];
  for (let i = 0; i < POINTS; i++) {
    const a = (i / POINTS) * TAU;
    // Co-prime-ish harmonics (3, 5, 2) at different rates: the sum never
    // repeats over a short window, so the motion doesn't look looped.
    const wobble =
      Math.sin(a * 3 + t * TAU) * 0.55 +
      Math.sin(a * 5 - t * TAU * 2) * 0.28 +
      Math.sin(a * 2 + t * TAU * 3) * 0.22;
    const r = radius * (1 + amp * wobble);
    xs.push(cx + Math.cos(a) * r);
    ys.push(cy + Math.sin(a) * r);
  }

  let d = `M${round1(xs[0]!)},${round1(ys[0]!)}`;
  for (let i = 0; i < POINTS; i++) {
    const p0 = (i - 1 + POINTS) % POINTS;
    const p1 = i;
    const p2 = (i + 1) % POINTS;
    const p3 = (i + 2) % POINTS;
    // Catmull-Rom → Bézier: the control points are the neighbours' tangents,
    // scaled by 1/6. Closed, so the indices wrap.
    const c1x = xs[p1]! + (xs[p2]! - xs[p0]!) / 6;
    const c1y = ys[p1]! + (ys[p2]! - ys[p0]!) / 6;
    const c2x = xs[p2]! - (xs[p3]! - xs[p1]!) / 6;
    const c2y = ys[p2]! - (ys[p3]! - ys[p1]!) / 6;
    d += `C${round1(c1x)},${round1(c1y)} ${round1(c2x)},${round1(c2y)} ${round1(xs[p2]!)},${round1(ys[p2]!)}`;
  }
  return `${d}Z`;
}

/**
 * A microphone level, smoothed into something worth watching.
 *
 * Raw RMS arrives roughly fifteen times a second and jumps around inside a
 * syllable; bound straight to a shape it looks like a fault, not a voice. This
 * is the envelope follower every level meter uses: **fast attack, slow
 * release** — snap up to a new peak so the orb answers the instant you speak,
 * fall away gently so it glides back to rest instead of flickering.
 */
export function useAudioLevel(): {
  level: SharedValue<number>;
  push: (v: number) => void;
} {
  const level = useSharedValue(0);
  const push = useCallback(
    (v: number) => {
      const next = v < 0 ? 0 : v > 1 ? 1 : v;
      const rising = next > level.value;
      level.value = withTiming(next, {
        duration: rising ? 90 : 340,
        easing: rising ? Easing.out(Easing.quad) : Easing.inOut(Easing.quad),
      });
    },
    [level],
  );
  return { level, push };
}

/** How far the rim can travel: a little at rest, a lot at full voice. */
export const IDLE_AMP = 0.035;
export const VOICE_AMP = 0.11;

/** The aura trails the orb: bigger, softer, and more freely moving. */
export const AURA_RADIUS = 1.16;
export const AURA_RADIUS_GAIN = 0.1;
export const AURA_AMP_GAIN = 1.5;

/** Peak of the three harmonics, i.e. the most a crest can push the rim out. */
export const MAX_WOBBLE = 0.55 + 0.28 + 0.22;

/**
 * Canvas size as a multiple of the orb's diameter.
 *
 * Sized from the worst case the aura can actually reach — full level, crests
 * aligned — rather than picked by eye. At 1.5 the loudest crests were clipped
 * flat against the edge of the SVG, which only shows when someone raises their
 * voice at it.
 *
 * `HULL_MARGIN` covers the Bézier control points, which sit outside the rim
 * samples the harmonics produce. A cubic curve stays inside the convex hull of
 * its control points, so bounding those bounds the drawing. 1.05 is measured,
 * not guessed: the true hull peaks at 1.5613 diameters against an analytic rim
 * bound of 1.5478. `WaveOrb.test.ts` holds all of this to the maths.
 */
const HULL_MARGIN = 1.05;
export const BOX_SCALE =
  Math.ceil(
    (AURA_RADIUS + AURA_RADIUS_GAIN) *
      (1 + (IDLE_AMP + VOICE_AMP) * AURA_AMP_GAIN * MAX_WOBBLE) *
      HULL_MARGIN *
      100,
  ) / 100;

export function WaveOrb({
  size,
  ramp,
  level,
  aura,
  children,
}: {
  /** Diameter of the orb at rest. */
  size: number;
  /** Two-stop gradient, dark end first. */
  ramp: readonly [string, string];
  level: SharedValue<number>;
  /** Whether to draw the outer aura — on while the line is live. */
  aura: boolean;
  /** The state glyph, centred over the blob. */
  children: React.ReactNode;
}) {
  // The rim overshoots the nominal radius, and the aura further still, so the
  // canvas is bigger than the orb or the crests would be clipped flat.
  const box = Math.ceil(size * BOX_SCALE);
  const c = box / 2;
  const radius = size / 2;

  const t = useSharedValue(0);
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    if (reduceMotion) {
      t.value = 0;
      return;
    }
    // 0→1 on a loop. Every harmonic advances by a whole number of turns per
    // cycle, so the wrap is seamless and there is no visible jump.
    t.value = withRepeat(
      withTiming(1, { duration: 9000, easing: Easing.linear }),
      -1,
      false,
    );
  }, [reduceMotion, t]);

  const orbProps = useAnimatedProps(() => {
    const amp = IDLE_AMP + level.value * VOICE_AMP;
    // The orb also swells a little, so loud speech reads in the silhouette as
    // well as the rim — but only a little: a control that jumps on every
    // syllable is noise, not feedback.
    const r = radius * (1 + level.value * 0.05);
    return { d: blobPath(c, c, r, amp, t.value) };
  });

  // The aura is the same shape, larger, softer, and a third of a cycle behind,
  // so the two rims never crest together and the pair looks like one body of
  // light rather than two rings.
  const auraProps = useAnimatedProps(() => {
    const amp = (IDLE_AMP + level.value * VOICE_AMP) * AURA_AMP_GAIN;
    const r = radius * (AURA_RADIUS + level.value * AURA_RADIUS_GAIN);
    return { d: blobPath(c, c, r, amp, t.value + 0.33) };
  });

  return (
    <View style={{ height: box, width: box, alignItems: "center", justifyContent: "center" }}>
      <Svg width={box} height={box} pointerEvents="none" style={StyleSheet.absoluteFill}>
        <Defs>
          <LinearGradient id="waveOrbFill" x1="0" y1="0" x2="1" y2="1">
            <Stop offset="0" stopColor={ramp[0]} />
            <Stop offset="1" stopColor={ramp[1]} />
          </LinearGradient>
        </Defs>
        {aura && <AnimatedPath animatedProps={auraProps} fill={ramp[1]} fillOpacity={0.16} />}
        <AnimatedPath animatedProps={orbProps} fill="url(#waveOrbFill)" />
      </Svg>
      {children}
    </View>
  );
}
