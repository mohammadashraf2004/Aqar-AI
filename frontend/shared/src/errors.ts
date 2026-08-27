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
