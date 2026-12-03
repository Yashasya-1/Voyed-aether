import { describe, expect, it } from "vitest";
import { NAVIGATION, ROUTE_REDIRECTS, canAccess, findByHref, itemForPath, navigationFor, sectionForPath } from "./navigation";
import { effectiveRole, pickActiveOrg, type Membership } from "./roles";
import { safeNextPath } from "./utils";
import { decide } from "./route-guard";
import { applyRememberPreference } from "./supabase/cookies";
import { authErrorMessage, validateNewPassword } from "./auth-errors";
import { parseLatLon } from "./geo";

const labels = (role: Parameters<typeof navigationFor>[0]) => navigationFor(role).flatMap((s) => s.items.map((i) => i.slug));

describe("role-based navigation (Phase 4.6 information architecture)", () => {
  const all = NAVIGATION.flatMap((s) => s.items);
  it("has exactly the nine workspaces, in order", () => {
    expect(NAVIGATION.map((s) => s.label)).toEqual(["Overview", "Earth Intelligence", "Space Intelligence", "Infrastructure", "Analysis", "Alerts", "Reports", "Research", "Settings"]);
    expect(NAVIGATION.map((s) => s.href)).toEqual(["/overview", "/earth", "/space", "/infrastructure", "/analysis", "/alerts", "/reports", "/research", "/settings"]);
  });
  it("every href is unique among listed pages, and every workspace landing is a listed page", () => {
    const listed = all.filter((i) => !i.hidden).map((i) => i.href);
    expect(new Set(listed).size).toBe(listed.length);
    for (const s of NAVIGATION) expect(listed).toContain(s.href);
  });
  it("engine identifiers are search keywords, never navigation labels", () => {
    expect(all.some((i) => /AETHER-/.test(i.label))).toBe(false);
    expect(all.some((i) => i.keywords?.some((k) => k.startsWith("AETHER-")))).toBe(true);
  });
  it("viewer sees no administration or analysis-running tools", () => {
    const v = labels("viewer");
    for (const hidden of ["team", "organisation", "integrations", "system", "new", "advanced", "register"]) expect(v).not.toContain(hidden);
    for (const shown of ["overview", "account", "preferences", "model-performance", "capabilities"]) expect(v).toContain(shown);
  });
  it("org admin can manage the team but not platform health or organisations", () => {
    const a = labels("org_admin");
    expect(a).toContain("team");
    expect(a).not.toContain("system");
    expect(a).not.toContain("organisation");
  });
  it("super admin sees every item", () => expect(labels("super_admin").length).toBe(all.length));
  it("viewer cannot open the registration wizard", () => expect(canAccess("viewer", findByHref("/infrastructure/new"))).toBe(false));
  it("no role ⇒ no navigation", () => expect(navigationFor(null)).toEqual([]));
  it("canAccess enforces the same table server-side", () => {
    expect(canAccess("viewer", findByHref("/settings/team"))).toBe(false);
    expect(canAccess("org_admin", findByHref("/settings/team"))).toBe(true);
    expect(canAccess("analyst", findByHref("/settings/system"))).toBe(false);
    expect(canAccess("viewer", findByHref("/analysis/new"))).toBe(false);
    expect(canAccess("analyst", findByHref("/analysis/new"))).toBe(true);
  });
  it("findByHref prefers the listed page over a hidden alias", () => expect(findByHref("/analysis/advanced")?.slug).toBe("advanced"));
  it("paths resolve to their workspace and tab", () => {
    expect(sectionForPath("/infrastructure/assets/abc")?.id).toBe("infrastructure");
    expect(sectionForPath("/analysis/0000")?.id).toBe("analysis");
    expect(itemForPath("/earth/flood-intelligence")?.slug).toBe("flood-intelligence");
    expect(itemForPath("/settings")?.slug).toBe("account");
  });
  it("every legacy route redirects to a route that exists in the navigation", () => {
    const hrefs = new Set(all.map((i) => i.href));
    for (const r of ROUTE_REDIRECTS) expect(hrefs.has(r.destination), r.destination).toBe(true);
    expect(ROUTE_REDIRECTS.find((r) => r.source === "/dashboard")?.destination).toBe("/overview");
  });
  it("no module claims to be fully operational", () => {
    expect(all.some((i) => i.status === "operational")).toBe(false);
  });
});

describe("roles", () => {
  const ms: Membership[] = [{ organisation_id: "a", role: "viewer" }, { organisation_id: "b", role: "org_admin" }];
  it("super admin dominates", () => expect(effectiveRole(true, ms, "a")).toBe("super_admin"));
  it("role follows active org", () => expect(effectiveRole(false, ms, "b")).toBe("org_admin"));
  it("ignores an active-org cookie for an org the user does not belong to", () => expect(pickActiveOrg(ms, "evil")).toBe("a"));
  it("no memberships ⇒ no role", () => expect(effectiveRole(false, [], null)).toBeNull());
});

describe("redirect safety", () => {
  it.each([["/overview", "/overview"], ["//evil.com", "/overview"], ["https://evil.com", "/overview"], ["/\\evil.com", "/overview"], [null, "/overview"], ["/x\r\nSet-Cookie:a", "/overview"]])(
    "safeNextPath(%s) = %s", (input, out) => expect(safeNextPath(input as string | null)).toBe(out));
});

describe("route guard (unauthenticated users cannot access protected pages)", () => {
  it("redirects protected pages to login with next", () => expect(decide("/overview", "?view=space", false)).toEqual({ action: "redirect", to: "/login?next=%2Foverview%3Fview%3Dspace" }));
  it("protects every navigation route", () => {
    for (const s of NAVIGATION) for (const i of s.items) expect(decide(i.href, "", false).action).toBe("redirect");
  });
  it("protects update-password", () => expect(decide("/update-password", "", false).action).toBe("redirect"));
  it("allows public auth pages", () => {
    for (const p of ["/login", "/forgot-password", "/auth/confirm"]) expect(decide(p, "", false).action).toBe("next");
  });
  it("sends authenticated users away from /login", () => expect(decide("/login", "", true)).toEqual({ action: "redirect", to: "/overview" }));
  it("lets API handlers answer 401 themselves", () => expect(decide("/api/aether/v1/x", "", false).action).toBe("next"));
});

describe("remember me", () => {
  it("keeps persistence when remembered", () => expect(applyRememberPreference({ maxAge: 100, path: "/" }, true)).toEqual({ maxAge: 100, path: "/" }));
  it("produces session cookies when not remembered", () => expect(applyRememberPreference({ maxAge: 100, expires: new Date(), path: "/" }, false)).toEqual({ path: "/" }));
});

describe("auth error handling", () => {
  it("does not reveal whether an account exists", () => {
    expect(authErrorMessage({ code: "invalid_credentials" })).toBe("Incorrect email address or password.");
    expect(authErrorMessage({ message: "Invalid login credentials" })).toBe("Incorrect email address or password.");
  });
  it("maps rate limits", () => expect(authErrorMessage({ status: 429 })).toMatch(/Too many/));
  it("validates new passwords", () => {
    expect(validateNewPassword("short", "short")).toMatch(/at least/);
    expect(validateNewPassword("alllowercase123", "alllowercase123")).toMatch(/upper/);
    expect(validateNewPassword("GoodPassword123", "GoodPassword124")).toMatch(/match/);
    expect(validateNewPassword("GoodPassword123", "GoodPassword123")).toBeNull();
  });
});

describe("globe coordinate search", () => {
  it("parses lat, lon", () => expect(parseLatLon("23.18, 79.98")).toEqual({ lat: 23.18, lon: 79.98 }));
  it("rejects out-of-range values", () => expect(parseLatLon("95, 10")).toBeNull());
  it("rejects text", () => expect(parseLatLon("Jabalpur")).toBeNull());
});
