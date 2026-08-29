import {
  AURA_AMP_GAIN,
  AURA_RADIUS,
  AURA_RADIUS_GAIN,
  BOX_SCALE,
  IDLE_AMP,
  VOICE_AMP,
  blobPath,
} from "../WaveOrb";

/**
 * The orb's rim is generated maths, and it runs on the UI thread inside a
 * worklet where a mistake shows up as a shape that is clipped, inverted or
 * simply absent — with no error anywhere. `blobPath` is deliberately pure so
 * the geometry can be pinned down here instead.
 */

const CX = 100;
const CY = 100;
const R = 60;

/** Every coordinate in the path, as numbers. */
function coords(d: string): number[] {
  return d
    .replace(/[MCZ]/g, " ")
    .split(/[\s,]+/)
    .filter(Boolean)
    .map(Number);
}

/** Furthest any on-curve rim sample sits from the centre. */
function maxRadius(d: string): number {
  const n = coords(d);
  let max = 0;
  for (let i = 0; i + 1 < n.length; i += 2) {
    max = Math.max(max, Math.hypot(n[i]! - CX, n[i + 1]! - CY));
  }
  return max;
}

describe("blobPath", () => {
  it("is a closed cubic path", () => {
    const d = blobPath(CX, CY, R, 0.1, 0.25);
    expect(d.startsWith("M")).toBe(true);
    expect(d.endsWith("Z")).toBe(true);
    // Curves, not line segments — a polygon here would read as faceted.
    expect(d).toContain("C");
    expect(d).not.toMatch(/[LlHhVv]/);
  });

  it("never emits NaN", () => {
    // NaN anywhere silently drops the whole path, leaving an invisible orb.
    for (const amp of [0, 0.035, 0.11, 1]) {
      for (const t of [0, 0.33, 0.5, 1, 1.33]) {
        expect(coords(blobPath(CX, CY, R, amp, t)).every(Number.isFinite)).toBe(true);
      }
    }
  });

  it("is a circle at zero amplitude", () => {
    const n = coords(blobPath(CX, CY, R, 0, 0.4));
    for (let i = 0; i + 1 < n.length; i += 2) {
      // Bézier control points sit slightly off the circle; the tolerance
      // covers them while still catching a radius that is plain wrong.
      expect(Math.hypot(n[i]! - CX, n[i + 1]! - CY)).toBeCloseTo(R, -1);
    }
  });

  it("deforms further as the level rises", () => {
    const quiet = maxRadius(blobPath(CX, CY, R, 0.035, 0.2));
    const loud = maxRadius(blobPath(CX, CY, R, 0.11, 0.2));
    expect(loud).toBeGreaterThan(quiet);
  });

  it("stays inside the canvas the component reserves, even at full volume", () => {
    // Read from the component's own constants, so the canvas and the shape can
    // never drift apart. The first version of this clipped the aura's crests
    // flat — visible only when someone actually raised their voice at it.
    const auraR = R * (AURA_RADIUS + AURA_RADIUS_GAIN);
    const auraAmp = (IDLE_AMP + VOICE_AMP) * AURA_AMP_GAIN;
    const halfBox = R * 2 * BOX_SCALE * 0.5;
    for (let t = 0; t < 1; t += 0.05) {
      expect(maxRadius(blobPath(CX, CY, auraR, auraAmp, t))).toBeLessThanOrEqual(halfBox);
    }
  });

  it("moves as time advances", () => {
    // A static path means the loop driver is not reaching the worklet.
    expect(blobPath(CX, CY, R, 0.1, 0)).not.toEqual(blobPath(CX, CY, R, 0.1, 0.1));
  });

  it("wraps seamlessly at the end of a cycle", () => {
    // Every harmonic turns a whole number of times per cycle, so t=0 and t=1
    // are the same shape and the loop has no visible jump.
    expect(blobPath(CX, CY, R, 0.1, 0)).toEqual(blobPath(CX, CY, R, 0.1, 1));
  });
});
