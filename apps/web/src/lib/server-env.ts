import "server-only";

/** Server-only configuration. Importing this file from a client component fails the build. */
export function backendUrl(): string | null {
  const v = process.env.AETHER_API_URL;
  return v ? v.replace(/\/$/, "") : null;
}

export function siteUrl(): string {
  return (process.env.SITE_URL || "http://localhost:3000").replace(/\/$/, "");
}
