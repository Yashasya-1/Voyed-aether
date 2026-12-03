import { describe, expect, it } from "vitest";
import { NAVIGATION, canAccess, findByHref, navigationFor } from "./navigation";
import { effectiveRole, pickActiveOrg, type Membership } from "./roles";
import { safeNextPath } from "./utils";
import { decide } from "./route-guard";
import { applyRememberPreference } from "./supabase/cookies";
import { authErrorMessage, validateNewPassword } from "./auth-errors";
import { parseLatLon } from "./geo";

const labels = (role: Parameters<typeof navigationFor>[0]) => navigationFor(role).flatMap((s) => s.items.map((i) => i.slug));

describe("role-based navigation", () => {
  it("contains every section and item required by the specification", () => {
    expect(NAVIGATION.map((s) => s.label)).toEqual(["Overview", "Earth Intelligence", "Space Intelligence", "Infrastructure", "Research", "Administration"]);
    expect(NAVIGATION.flatMap((s) => s.items).length).toBe(44);   // Phase 4: +9 Earth AI pages
  });
  it("viewer sees no administration except settings and no research tools", () => {
    const v = labels("viewer");
    expect(v).toContain("mission-control");
    expect(v).toContain("settings");
    for (const hidden of ["user-management", "system-health", "data-sources", "organisation-management", "scientific-workspace", "dataset-explorer", "scenario-analysis"])
      expect(v).not.toContain(hidden);
    expect(v).toContain("model-performance");   // Phase 4: evidence of model performance is visible to every role (read-only)
  });
  it("org admin can manage users but not platform health or organisations", () => {
    const a = labels("org_admin");
    expect(a).toContain("user-management");
    expect(a).not.toContain("system-health");
    expect(a).not.toContain("organisation-management");
  });
  it("super admin sees all 44 items", () => expect(labels("super_admin").length).toBe(44));
  it("viewer cannot open the registration wizard", () => expect(canAccess("viewer", findByHref("/infrastructure/new"))).toBe(false));
  it("no role ⇒ no navigation", () => expect(navigationFor(null)).toEqual([]));
  it("canAccess enforces the same table server-side", () => {
    expect(canAccess("viewer", findByHref("/administration/user-management"))).toBe(false);
    expect(canAccess("org_admin", findByHref("/administration/user-management"))).toBe(true);
    expect(canAccess("analyst", findByHref("/administration/system-health"))).toBe(false);
  });
  it("no module claims to be fully operational in Phase 1", () => {
    expect(NAVIGATION.flatMap((s) => s.items).some((i) => i.status === "operational")).toBe(false);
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
  it.each([["/dashboard", "/dashboard"], ["//evil.com", "/dashboard"], ["https://evil.com", "/dashboard"], ["/\\evil.com", "/dashboard"], [null, "/dashboard"], ["/x\r\nSet-Cookie:a", "/dashboard"]])(
    "safeNextPath(%s) = %s", (input, out) => expect(safeNextPath(input as string | null)).toBe(out));
});

describe("route guard (unauthenticated users cannot access protected pages)", () => {
  it("redirects protected pages to login with next", () => expect(decide("/dashboard", "?view=space", false)).toEqual({ action: "redirect", to: "/login?next=%2Fdashboard%3Fview%3Dspace" }));
  it("protects every navigation route", () => {
    for (const s of NAVIGATION) for (const i of s.items) expect(decide(i.href, "", false).action).toBe("redirect");
  });
  it("protects update-password", () => expect(decide("/update-password", "", false).action).toBe("redirect"));
  it("allows public auth pages", () => {
    for (const p of ["/login", "/forgot-password", "/auth/confirm"]) expect(decide(p, "", false).action).toBe("next");
  });
  it("sends authenticated users away from /login", () => expect(decide("/login", "", true)).toEqual({ action: "redirect", to: "/dashboard" }));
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
