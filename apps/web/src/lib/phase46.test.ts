import { describe, expect, it } from "vitest";
import { failureKind } from "./science";
import { jobDisplayState } from "@/components/system/states";

describe("failure states (shared by every page)", () => {
  it("treats gateway errors and network failures as the backend starting (cold start)", () => {
    expect(failureKind(null, null)).toBe("backend_starting");
    expect(failureKind(502, null)).toBe("backend_starting");
    expect(failureKind(504, null)).toBe("backend_starting");
    expect(failureKind(503, { detail: { code: "backend_unavailable" } })).toBe("backend_starting");
  });
  it("distinguishes an upstream science provider outage from the backend being asleep", () => {
    expect(failureKind(503, { detail: { code: "upstream_unavailable" } })).toBe("provider_unavailable");
    expect(failureKind(503, { detail: { code: "credentials_missing" } })).toBe("provider_unavailable");
  });
  it("maps auth and validation statuses", () => {
    expect(failureKind(401, null)).toBe("unauthorised");
    expect(failureKind(403, null)).toBe("forbidden");
    expect(failureKind(404, null)).toBe("not_found");
    expect(failureKind(409, null)).toBe("invalid");
    expect(failureKind(422, null)).toBe("invalid");
    expect(failureKind(500, null)).toBe("error");
  });
});

describe("analysis job display states (durable queue)", () => {
  it("shows interrupted when the worker gave up after a restart", () => {
    expect(jobDisplayState({ status: "failed", error: { type: "Interrupted" } })).toBe("interrupted");
    expect(jobDisplayState({ status: "failed", error: { message: "boom" } })).toBe("failed");
  });
  it("shows retrying for a second attempt", () => {
    expect(jobDisplayState({ status: "queued", attempts: 2 })).toBe("retrying");
    expect(jobDisplayState({ status: "processing", attempts: 1 })).toBe("processing");
  });
  it("never invents a state for an unknown status", () => expect(jobDisplayState({ status: "weird" })).toBe("failed"));
});
