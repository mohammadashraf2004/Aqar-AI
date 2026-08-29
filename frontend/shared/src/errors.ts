export type FieldErrors = Record<string, string>;

export class ApiError extends Error {
  readonly status: number;
  readonly fieldErrors: FieldErrors;
  readonly raw: unknown;

  constructor(status: number, message: string, fieldErrors: FieldErrors = {}, raw?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fieldErrors = fieldErrors;
    this.raw = raw;
  }

  get isAuth(): boolean {
    return this.status === 401;
  }
  get isForbidden(): boolean {
    return this.status === 403;
  }
  get isNotFound(): boolean {
    return this.status === 404;
  }
  get isValidation(): boolean {
    return this.status === 422;
  }
  get isRateLimited(): boolean {
    return this.status === 429;
  }
}

interface FastApiDetailItem {
  loc?: (string | number)[];
  msg?: string;
}

/** Turn any thrown/HTTP error into a user-safe message + field map (spec §32). */
export function normalizeError(err: unknown): { message: string; fieldErrors: FieldErrors } {
  if (err instanceof ApiError) {
    if (err.isAuth) return { message: "Your session expired. Please sign in again.", fieldErrors: {} };
    if (err.isForbidden) return { message: "You don't have access to this.", fieldErrors: err.fieldErrors };
    if (err.isNotFound) return { message: "We couldn't find that.", fieldErrors: {} };
    if (err.isRateLimited) return { message: "Too many requests — try again shortly.", fieldErrors: {} };
    if (err.isValidation) return { message: "Please check the highlighted fields.", fieldErrors: err.fieldErrors };
    if (err.status >= 500) return { message: "Something went wrong. Please try again.", fieldErrors: {} };
    return { message: err.message || "Request failed.", fieldErrors: err.fieldErrors };
  }
  if (err instanceof TypeError) {
    return { message: "Check your connection and try again.", fieldErrors: {} };
  }
  return { message: "Something went wrong. Please try again.", fieldErrors: {} };
}

/** Everything worth logging about a failed request. Never rendered to a user. */
export interface ErrorReport {
  status: number | null;
  /** The server's own wording, not the friendly copy shown on screen. */
  message: string;
  /** Correlates with the backend's structured logs — every error body carries one. */
  requestId: string | null;
  fieldErrors: FieldErrors;
}

/**
 * Pull the diagnosable facts out of a thrown error.
 *
 * `normalizeError` deliberately flattens everything into one safe sentence for
 * the UI, which is exactly what you don't want in a log: "Please check the
 * highlighted fields" is unactionable, while `422 / password / String should
 * have at least 12 characters / request_id abc123` names the bug and points at
 * the matching backend log line.
 */
export function describeError(err: unknown): ErrorReport {
  if (err instanceof ApiError) {
    const raw = err.raw;
    const requestId =
      raw && typeof raw === "object" && "request_id" in raw
        ? String((raw as { request_id: unknown }).request_id)
        : null;
    return {
      status: err.status,
      message: err.message,
      requestId,
      fieldErrors: err.fieldErrors,
    };
  }
  return {
    status: null,
    message: err instanceof Error ? err.message : String(err),
    requestId: null,
    fieldErrors: {},
  };
}

/** One-line form for a console log: `422 password="…too short" request_id=abc`. */
export function formatErrorReport(report: ErrorReport): string {
  const parts = [report.status === null ? "network" : String(report.status), report.message];
  for (const [field, msg] of Object.entries(report.fieldErrors)) {
    parts.push(`${field}="${msg}"`);
  }
  if (report.requestId) parts.push(`request_id=${report.requestId}`);
  return parts.join(" · ");
}

export function parseFastApiDetail(body: unknown): { message: string; fieldErrors: FieldErrors } {
  const fieldErrors: FieldErrors = {};
  let message = "Request failed.";
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") {
      message = detail;
    } else if (Array.isArray(detail)) {
      for (const item of detail as FastApiDetailItem[]) {
        const field = item.loc?.filter((p) => p !== "body").join(".") ?? "_";
        if (item.msg) fieldErrors[field] = item.msg;
      }
      message = "Please check the highlighted fields.";
    }
  }
  return { message, fieldErrors };
}
