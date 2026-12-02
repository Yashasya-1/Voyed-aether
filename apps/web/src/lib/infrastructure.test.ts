import { describe, expect, it } from "vitest";
import { toGeometry } from "@/components/infrastructure/geometry-picker";
import { CLASS_LABEL, paramValue, THRESHOLD_SUGGESTIONS, type Parameter } from "@/lib/infrastructure";

describe("geometry capture", () => {
  it("point uses the last click", () => expect(toGeometry("point", [[1, 2], [3, 4]]).geometry).toEqual({ type: "Point", coordinates: [3, 4] }));
  it("line needs two vertices", () => {
    expect(toGeometry("line", [[1, 2]]).error).toMatch(/2 vertices/);
    expect(toGeometry("line", [[1, 2], [3, 4]]).geometry?.type).toBe("LineString");
  });
  it("polygon ring is closed", () => {
    const g = toGeometry("polygon", [[0, 0], [1, 0], [1, 1]]).geometry!;
    expect((g.coordinates as number[][][])[0]).toEqual([[0, 0], [1, 0], [1, 1], [0, 0]]);
  });
  it("bbox is ordered west,south,east,north regardless of click order", () => expect(toGeometry("bbox", [[5, 6], [1, 2]]).bbox).toEqual([1, 2, 5, 6]));
});

describe("infrastructure display rules", () => {
  const base: Parameter = { id: "x", key: "k", section: "engineering", value_num: null, value_text: null, value_json: null, unit: null, provenance: "unknown",
    source_reference: null, uncertainty: null, updated_at: "" };
  it("unknown parameters display as unknown, never a value", () => expect(paramValue({ ...base, value_num: 5 })).toBe("unknown"));
  it("numeric parameters show units", () => expect(paramValue({ ...base, provenance: "user_provided", value_num: 50, unit: "MW" })).toBe("50 MW"));
  it("threshold suggestions carry names only — never limit values", () => {
    for (const list of Object.values(THRESHOLD_SUGGESTIONS)) for (const s of list) expect(Object.keys(s).sort()).toEqual(["name", "operator", "variable"]);
  });
  it("all four threshold classes are labelled", () => expect(Object.keys(CLASS_LABEL).sort()).toEqual(["approaching_limits", "insufficient_information", "threshold_exceeded", "within_limits"]));
});
