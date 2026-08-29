import { describe, expect, it } from "vitest";

import {
  ApiError,
  describeError,
  formatErrorReport,
  normalizeError,
  parseFastApiDetail,
} from "../errors";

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

describe("describeError", () => {
  it("keeps the server's own wording, the status, the fields and the request id", () => {
    const body = {
      detail: [{ loc: ["body", "password"], msg: "String should have at least 12 characters" }],
      request_id: "251c769422aa4ac4",
    };
    const { message, fieldErrors } = parseFastApiDetail(body);
    const report = describeError(new ApiError(422, message, fieldErrors, body));

    expect(report.status).toBe(422);
    expect(report.requestId).toBe("251c769422aa4ac4");
    expect(report.fieldErrors.password).toMatch(/at least 12 characters/);
  });

  it("survives a non-ApiError throw", () => {
    const report = describeError(new TypeError("Network request failed"));
    expect(report.status).toBeNull();
    expect(report.message).toBe("Network request failed");
    expect(report.requestId).toBeNull();
  });

  it("survives an error body with no request_id", () => {
    expect(describeError(new ApiError(500, "boom", {}, { detail: "boom" })).requestId).toBeNull();
  });
});

describe("formatErrorReport", () => {
  it("renders one greppable line naming the field and the request id", () => {
    const line = formatErrorReport({
      status: 422,
      message: "Please check the highlighted fields.",
      requestId: "abc123",
      fieldErrors: { password: "too short" },
    });
    expect(line).toContain("422");
    expect(line).toContain('password="too short"');
    expect(line).toContain("request_id=abc123");
  });

  it("labels a transport failure rather than printing a null status", () => {
    const line = formatErrorReport({
      status: null,
      message: "Network request failed",
      requestId: null,
      fieldErrors: {},
    });
    expect(line).toContain("network");
    expect(line).not.toContain("null");
  });
});
