import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { createApiClient } from "../client";

function mkResponse(status: number, body?: unknown): Response {
  return {
    status,
    ok: status >= 200 && status < 300,
    text: () => Promise.resolve(body === undefined ? "" : JSON.stringify(body)),
  } as unknown as Response;
}

const fetchMock = vi.fn();

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

describe("createApiClient", () => {
  it("attaches the bearer token and parses JSON", async () => {
    fetchMock.mockResolvedValueOnce(mkResponse(200, { ok: 1 }));
    const client = createApiClient({ baseUrl: "http://x", getAccessToken: () => "tok" });

    const out = await client.get<{ ok: number }>("/api/v1/thing");

    expect(out).toEqual({ ok: 1 });
    const headers = (fetchMock.mock.calls[0]![1] as RequestInit).headers as Record<string, string>;
    expect(headers["Authorization"]).toBe("Bearer tok");
  });

  it("omits the bearer for anonymous requests", async () => {
    fetchMock.mockResolvedValueOnce(mkResponse(200, {}));
    const client = createApiClient({ baseUrl: "http://x", getAccessToken: () => "tok" });

    await client.get("/api/v1/public", { anonymous: true });

    const headers = (fetchMock.mock.calls[0]![1] as RequestInit).headers as Record<string, string>;
    expect(headers["Authorization"]).toBeUndefined();
  });

  it("refreshes once on 401 then retries the original request", async () => {
    fetchMock
      .mockResolvedValueOnce(mkResponse(401, { detail: "expired" }))
      .mockResolvedValueOnce(mkResponse(200, { ok: 1 }));
    const refresh = vi.fn().mockResolvedValue({ access_token: "new", refresh_token: "r" });
    const client = createApiClient({ baseUrl: "http://x", getAccessToken: () => "old", refresh });

    await client.get("/api/v1/thing");

    expect(refresh).toHaveBeenCalledTimes(1);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("signs out when refresh returns null", async () => {
    fetchMock.mockResolvedValueOnce(mkResponse(401, { detail: "expired" }));
    const onSignOut = vi.fn();
    const client = createApiClient({
      baseUrl: "http://x",
      getAccessToken: () => "old",
      refresh: () => Promise.resolve(null),
      onSignOut,
    });

    await expect(client.get("/api/v1/thing")).rejects.toMatchObject({ status: 401 });
    expect(onSignOut).toHaveBeenCalledTimes(1);
  });

  it("returns undefined for 204", async () => {
    fetchMock.mockResolvedValueOnce(mkResponse(204));
    const client = createApiClient({ baseUrl: "http://x", getAccessToken: () => null });
    await expect(client.del("/api/v1/thing")).resolves.toBeUndefined();
  });

  it("throws an ApiError carrying status + fieldErrors on non-2xx", async () => {
    fetchMock.mockResolvedValueOnce(
      mkResponse(422, { detail: [{ loc: ["body", "x"], msg: "bad" }] }),
    );
    const client = createApiClient({ baseUrl: "http://x", getAccessToken: () => null });

    await expect(client.post("/api/v1/thing", {})).rejects.toMatchObject({
      status: 422,
      fieldErrors: { x: "bad" },
    });
  });

  it("builds a query string from the query option", async () => {
    fetchMock.mockResolvedValueOnce(mkResponse(200, {}));
    const client = createApiClient({ baseUrl: "http://x", getAccessToken: () => null });

    await client.get("/api/v1/thing", { anonymous: true, query: { a: 1, b: "two", c: undefined } });

    expect(fetchMock.mock.calls[0]![0]).toBe("http://x/api/v1/thing?a=1&b=two");
  });
});
