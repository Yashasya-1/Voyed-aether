# Phase 4.5 — Training/Inference Compatibility

## Mechanism

Every trained model registers an `input_schema`:

```json
{ "preprocessing_version": "aether-s1-prep/1", "feature_set": "s1-flood-features/1",
  "accepted_sources": ["s1-grd-gee-sigma0-db/1"], "bands": ["VV", "VH"], "max_pixel_spacing_m": 12 }
```

Before applying a model, the API builds an `InputDescriptor(source_id, bands, pixel_spacing_m)` for the data it has just read and calls `check_compatibility(schema, descriptor)`. Any violation means the model is **not applied**. The engine then runs its baseline method, and the result states why:

```json
"model_info": { "baseline": "splitbased_otsu_vh_lee", "active_deployment": null, "applied": false,
                "not_applied_reasons": ["<source/convention mismatch: model expects sigma0_ellipsoid dB, input is gamma0_terrain_flattened>"],
                "input": { "source_id": "s1-rtc-pc-gamma0-linear/1", "pixel_spacing_m": 10.0 } }
```

The same rule applies when a model *is* activated: activation does not bypass the per-request compatibility check.

## Demonstration D (operational preprocessing)

| Case | Expected | Result |
|---|---|---|
| GRD-trained schema, RTC input, 10 m | refused (convention) | refused (`engines/tests/test_phase45_flood_v2.py::test_preprocessing_compatibility_rules`) |
| RTC-declared schema, RTC input, 10 m | compatible | compatible (same test) |
| RTC-declared schema, input decimated to 40 m | refused (pixel spacing) | refused (same test) |
| RTC-declared schema, only VH available | refused (missing polarisation) | refused (same test) |
| Model without a declared schema | never applied | refused (same test) |
| RTC nodata, zero and implausible values | NaN; dB input not converted twice | verified (same test) |
| Activated but incompatible model, through the API | baseline runs; reason recorded on the result | `services/api/tests/test_phase45_models.py::test_activated_but_incompatible_model_is_not_applied` |
| Activated compatible model, through the API | applied; model id/version stored on the hazard event | `…::test_compatible_activated_model_is_applied_and_recorded` |

## Status

Compatibility is enforced, tested and visible in results. No learned model in the registry declares the RTC source yet, so production flood maps use the baseline method. This is disclosed on the Research → Capabilities page and on each result.
