/** Pure routing policy used by proxy.ts (unit-tested). */
export const PUBLIC_PATHS = ["/login", "/forgot-password", "/auth/confirm", "/auth/error", "/auth/signout"];

export function isPublicPath(pathname: string): boolean {
  return PUBLIC_PATHS.some((p) => pathname === p || pathname.startsWith(p + "/"));
}

export type GuardDecision = { action: "next" } | { action: "redirect"; to: string };

export function decide(pathname: string, search: string, authenticated: boolean): GuardDecision {
  // API route handlers perform their own authentication and answer 401 (no HTML redirect).
  if (pathname.startsWith("/api/")) return { action: "next" };
  if (isPublicPath(pathname)) {
    if (authenticated && pathname === "/login") return { action: "redirect", to: "/dashboard" };
    return { action: "next" };
  }
  if (!authenticated) {
    const next = pathname === "/" ? "" : `?next=${encodeURIComponent(pathname + search)}`;
    return { action: "redirect", to: `/login${next}` };
  }
  return { action: "next" };
}
