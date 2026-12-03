import { describe, expect, it } from "vitest";
import { bboxArea, buildRequest, ENGINES } from "./earth-ai";

describe("Earth AI request builder", () => {
  it("rejects areas beyond the engine limit", () => {
    const r = buildRequest(ENGINES.flood_detection, { event_date: "2024-07-01" }, { bbox: [77, 28, 78, 29] });
    expect(r.error).toMatch(/exceeds/);
  });
  it("requires a region", () => {
    expect(buildRequest(ENGINES.drought, {}, {}).error).toMatch(/point/);
    expect(buildRequest(ENGINES.atmospheric_forecast, {}, {}).error).toMatch(/asset/);
  });
  it("builds a valid flood request with defaults and numeric coercion", () => {
    const r = buildRequest(ENGINES.flood_detection, { event_date: "2024-07-01", post_days: "8" }, { bbox: [77, 28, 77.1, 28.1] });
    expect(r.request).toMatchObject({ type: "flood_detection", bbox: [77, 28, 77.1, 28.1], post_days: 8, band: "VH", method: "otsu" });
  });
  it("validates numeric ranges and date rules", () => {
    expect(buildRequest(ENGINES.drought, { scale: "30" }, { point: [75, 26] }).error).toMatch(/between 1 and 24/);
    expect(buildRequest(ENGINES.flood_detection, { event_date: "2010-01-01" }, { bbox: [77, 28, 77.1, 28.1] }).error).toMatch(/2014-10-01/);
    expect(buildRequest(ENGINES.change_detection, { before_end: "2026-03-01", after_start: "2026-02-01" }, { bbox: [77, 28, 77.1, 28.1] }).error).toMatch(/after/);
  });
  it("prefers the asset over a point and formats datetimes", () => {
    expect(buildRequest(ENGINES.atmospheric_forecast, {}, { assetId: "a", point: [1, 2] }).request).toMatchObject({ asset_id: "a" });
    expect(buildRequest(ENGINES.data_fusion, { target_time: "2026-11-20T06:00" }, { bbox: [77, 28, 77.1, 28.1] }).request?.target_time).toBe("2026-11-20T06:00:00Z");
  });
  it("cyclone needs no region; bboxArea", () => {
    expect(buildRequest(ENGINES.cyclone, { season: "2020", name: "AMPHAN" }, {}).request).toMatchObject({ type: "cyclone", season: 2020, name: "AMPHAN" });
    expect(bboxArea([0, 0, 0.5, 0.2])).toBeCloseTo(0.1);
  });
});
