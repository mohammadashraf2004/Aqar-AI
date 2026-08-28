import { describe, expect, it } from "vitest";

import { ApiError, normalizeError, parseFastApiDetail } from "../errors";

describe("parseFastApiDetail", () => {
  it("maps a FastAPI detail[] to fieldErrors keyed by field", () => {
    const { fieldErrors, message } = parseFastApiDetail({
      detail: [
        { loc: ["body", "email"], msg: "invalid email", type: "value_error" },
        { loc: ["body", "password"], msg: "too short", type: "value_error" },
      ],
    });
    expect(fieldErrors).toEqual({ email: "invalid email", password: "too short" });
    expect(message).toMatch(/highlighted fields/i);
  });

  it("passes a string detail through as the message", () => {
    expect(parseFastApiDetail({ detail: "nope" }).message).toBe("nope");
  });
});

describe("normalizeError", () => {
  it("maps HTTP status to a user-safe message", () => {
    expect(normalizeError(new ApiError(401, "x")).message).toMatch(/session expired/i);
    expect(normalizeError(new ApiError(403, "x")).message).toMatch(/access/i);
    expect(normalizeError(new ApiError(404, "x")).message).toMatch(/find/i);
    expect(normalizeError(new ApiError(429, "x")).message).toMatch(/too many/i);
    expect(normalizeError(new ApiError(500, "x")).message).toMatch(/went wrong/i);
  });

  it("carries validation field errors through", () => {
    const err = new ApiError(422, "bad", { email: "invalid" });
    expect(normalizeError(err).fieldErrors).toEqual({ email: "invalid" });
  });

  it("treats a TypeError as a connectivity problem", () => {
    expect(normalizeError(new TypeError("fetch failed")).message).toMatch(/connection/i);
  });
});
