import { describe, expect, it, vi } from "vitest";

import { formatArea, formatEgp, formatEgpFromDecimal, matchPercent, relativeDays } from "../format";

describe("formatEgp", () => {
  it("renders integer piastres as grouped EGP", () => {
    expect(formatEgp(820_000_000)).toBe("8,200,000 EGP");
  });
  it("returns an em dash for null/undefined", () => {
    expect(formatEgp(null)).toBe("—");
    expect(formatEgp(undefined)).toBe("—");
  });
  it("supports a compact notation", () => {
    expect(formatEgp(820_000_000, { compact: true })).toMatch(/8\.2M/i);
  });
  it("switches the currency word for Arabic locales", () => {
    expect(formatEgp(100_00, { locale: "ar-EG" })).toContain("ج.م");
  });
});

describe("formatEgpFromDecimal", () => {
  it("accepts a decimal string", () => {
    expect(formatEgpFromDecimal("5000000")).toBe("5,000,000 EGP");
  });
  it("guards NaN", () => {
    expect(formatEgpFromDecimal("not-a-number")).toBe("—");
  });
});

describe("formatArea", () => {
  it("appends m²", () => {
    expect(formatArea(140)).toBe("140 m²");
  });
});

describe("matchPercent", () => {
  it("clamps to 0..100 and rounds", () => {
    expect(matchPercent(0.834)).toBe(83);
    expect(matchPercent(2)).toBe(100);
    expect(matchPercent(-1)).toBe(0);
  });
});

describe("relativeDays", () => {
  it("reports today for a fresh timestamp", () => {
    expect(relativeDays(new Date().toISOString())).toBe("today");
  });
  it("reports never for null", () => {
    expect(relativeDays(null)).toBe("never");
  });
  it("reports never for an unparseable timestamp", () => {
    expect(relativeDays("not-a-date")).toBe("never");
  });

  // Hermes ships no Intl.RelativeTimeFormat. This module used to build one at
  // import time, which threw while @re/shared was loading and blanked every
  // screen on device — nothing caught it, so guard the fallback here.
  it("falls back to plain English where Intl.RelativeTimeFormat is missing", async () => {
    const supported = Intl.RelativeTimeFormat;
    // @ts-expect-error — deleting it is how we stand in for Hermes.
    delete Intl.RelativeTimeFormat;
    try {
      vi.resetModules();
      const hermes = await import("../format");
      expect(hermes.relativeDays(new Date(Date.now() - 86_400_000).toISOString())).toBe("yesterday");
      expect(hermes.relativeDays(new Date(Date.now() - 3 * 86_400_000).toISOString())).toBe(
        "3 days ago",
      );
      expect(hermes.relativeDays(new Date().toISOString())).toBe("today");
    } finally {
      Object.defineProperty(Intl, "RelativeTimeFormat", { value: supported, configurable: true, writable: true });
      vi.resetModules();
    }
  });
});
