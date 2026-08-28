import { describe, expect, it } from "vitest";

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
});
