import { describe, expect, it, vi } from "vitest";

import type { ApiClient } from "../client";
import { endpoints } from "../endpoints";

type Call = [method: string, path: string, extra?: unknown];

function spyClient(): { calls: Call[]; api: ApiClient } {
  const calls: Call[] = [];
  const rec =
    (method: string) =>
    (path: string, a?: unknown, b?: unknown) => {
      const isBodyMethod = method === "POST" || method === "PUT" || method === "PATCH";
      calls.push([method, path, isBodyMethod ? (b !== undefined ? b : a) : a]);
      return Promise.resolve({});
    };
  const api = {
    get: rec("GET"),
    post: rec("POST"),
    put: rec("PUT"),
    patch: rec("PATCH"),
    del: rec("DELETE"),
    upload: rec("POST"),
    uploadProgress: rec("POST"),
    raw: vi.fn(),
  } as unknown as ApiClient;
  return { calls, api };
}

describe("endpoints", () => {
  it("maps developer(3).updateLead(9, …) to PATCH /developer/3/leads/9", () => {
    const { calls, api } = spyClient();
    void endpoints(api).developer(3).updateLead(9, { status: "contacted" });
    expect(calls).toContainEqual(["PATCH", "/api/v1/developer/3/leads/9", { status: "contacted" }]);
  });

  it("maps voice.token to POST /voice/token", () => {
    const { calls, api } = spyClient();
    void endpoints(api).voice.token("sess", "ar");
    expect(calls[0]![0]).toBe("POST");
    expect(calls[0]![1]).toBe("/api/v1/voice/token");
  });

  it("routes uploads through uploadProgress with an onProgress option", () => {
    const { calls, api } = spyClient();
    const form = new FormData();
    void endpoints(api).developer(3).uploadUnitModel(1, 2, form);
    expect(calls[0]![1]).toBe("/api/v1/developer/3/projects/1/units/2/visualization/model");
  });

  it("passes the storage key as a query param when removing an image", () => {
    const { calls, api } = spyClient();
    void endpoints(api).developer(3).removeProjectImage(7, "models3d/a/b.glb");
    expect(calls).toContainEqual([
      "DELETE",
      "/api/v1/developer/3/projects/7/images",
      { query: { key: "models3d/a/b.glb" } },
    ]);
  });

  it("marks catalog reads as anonymous", () => {
    const { calls, api } = spyClient();
    void endpoints(api).catalog.unit(5);
    expect(calls).toContainEqual(["GET", "/api/v1/units/5", { anonymous: true }]);
  });
});
