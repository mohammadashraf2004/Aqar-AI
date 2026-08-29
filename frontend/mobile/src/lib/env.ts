const url = process.env.EXPO_PUBLIC_API_URL ?? "http://localhost:5000";

export const env = {
  apiUrl: url.replace(/\/+$/, ""),
} as const;

/**
 * Absolute URL for a media reference returned by the API.
 *
 * The backend's local storage backend hands back an app-relative path
 * (`/api/v1/_local-storage/<key>`) rather than a presigned S3 URL, and
 * `<Image source={{ uri }}>` cannot resolve one — there is no document base on
 * a native client, so those images silently never load. S3/CDN URLs come back
 * absolute and pass through untouched.
 */
export function mediaUrl(uri: string | undefined | null): string | undefined {
  if (!uri) return undefined;
  if (/^[a-z][a-z0-9+.-]*:/i.test(uri)) return uri;
  return `${env.apiUrl}${uri.startsWith("/") ? "" : "/"}${uri}`;
}
