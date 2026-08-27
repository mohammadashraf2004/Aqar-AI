import { ApiError, parseFastApiDetail } from "./errors";

export interface TokenBundle {
  access_token: string;
  refresh_token: string;
}

export interface ApiClientOptions {
  baseUrl: string;
  /** Return the current access token (or null). */
  getAccessToken: () => string | null | Promise<string | null>;
  /** Called once on 401 after a request; return a fresh bundle or null to sign out. */
  refresh?: () => Promise<TokenBundle | null>;
  /** Called when auth is irrecoverable. */
  onSignOut?: () => void;
}

type Query = Record<string, string | number | boolean | undefined | null | (string | number)[]>;

export interface RequestOptions {
  query?: Query;
  /** Skip attaching the Authorization header. */
  anonymous?: boolean;
  signal?: AbortSignal;
}

function buildQuery(query?: Query): string {
  if (!query) return "";
  const usp = new URLSearchParams();
  for (const [k, v] of Object.entries(query)) {
    if (v === undefined || v === null) continue;
    if (Array.isArray(v)) v.forEach((item) => usp.append(k, String(item)));
    else usp.append(k, String(v));
  }
  const s = usp.toString();
  return s ? `?${s}` : "";
}

export interface ApiClient {
  get<T>(path: string, opts?: RequestOptions): Promise<T>;
  post<T>(path: string, body?: unknown, opts?: RequestOptions): Promise<T>;
  put<T>(path: string, body?: unknown, opts?: RequestOptions): Promise<T>;
  patch<T>(path: string, body?: unknown, opts?: RequestOptions): Promise<T>;
  del<T>(path: string, opts?: RequestOptions): Promise<T>;
  /** multipart/form-data upload; `fields` values are strings or Blob/File. */
  upload<T>(path: string, form: FormData, opts?: RequestOptions): Promise<T>;
  raw(path: string, init: RequestInit, opts?: RequestOptions): Promise<Response>;
}

export function createApiClient(options: ApiClientOptions): ApiClient {
  const base = options.baseUrl.replace(/\/+$/, "");

  async function request(
    method: string,
    path: string,
    body: unknown,
    opts: RequestOptions = {},
    isForm = false,
    _retried = false,
  ): Promise<Response> {
    const url = `${base}${path.startsWith("/") ? path : `/${path}`}${buildQuery(opts.query)}`;
    const headers: Record<string, string> = {};
    if (!isForm && body !== undefined) headers["Content-Type"] = "application/json";
    if (!opts.anonymous) {
      const token = await options.getAccessToken();
      if (token) headers["Authorization"] = `Bearer ${token}`;
    }

    const res = await fetch(url, {
      method,
      headers,
      body: isForm ? (body as FormData) : body === undefined ? undefined : JSON.stringify(body),
      signal: opts.signal,
    });

    if (res.status === 401 && !opts.anonymous && options.refresh && !_retried) {
      const bundle = await options.refresh();
      if (!bundle) {
        options.onSignOut?.();
      } else {
        return request(method, path, body, opts, isForm, true);
      }
    }
    return res;
  }

  async function parse<T>(res: Response): Promise<T> {
    if (res.status === 204) return undefined as T;
    const text = await res.text();
    const data = text ? (JSON.parse(text) as unknown) : null;
    if (!res.ok) {
      const { message, fieldErrors } = parseFastApiDetail(data);
      throw new ApiError(res.status, message, fieldErrors, data);
    }
    return data as T;
  }

  return {
    get: <T>(p: string, o?: RequestOptions) =>
      request("GET", p, undefined, o).then((r) => parse<T>(r)),
    post: <T>(p: string, b?: unknown, o?: RequestOptions) =>
      request("POST", p, b, o).then((r) => parse<T>(r)),
    put: <T>(p: string, b?: unknown, o?: RequestOptions) =>
      request("PUT", p, b, o).then((r) => parse<T>(r)),
    patch: <T>(p: string, b?: unknown, o?: RequestOptions) =>
      request("PATCH", p, b, o).then((r) => parse<T>(r)),
    del: <T>(p: string, o?: RequestOptions) =>
      request("DELETE", p, undefined, o).then((r) => parse<T>(r)),
    upload: <T>(p: string, form: FormData, o?: RequestOptions) =>
      request("POST", p, form, o, true).then((r) => parse<T>(r)),
    raw: (p: string, init: RequestInit, o?: RequestOptions) =>
      request(init.method ?? "GET", p, init.body, o, init.body instanceof FormData),
  };
}
