# Phase 4.5 — Independent Flood Validation

## What counts as independent here

| Reference | Independent of the method? | Used |
|---|---|---|
| Sen1Floods11 hand labels (drawn on Sentinel-2 by analysts) | Yes for the SAR methods: different sensor, human-drawn. Caveat: acquired up to a few days apart. | Yes: Phase 4 event holdout; Phase 4.5 LOEO (pending) |
| Copernicus EMS rapid-mapping products (Kerala 2018 EMSR296, etc.) | Partly: EMS itself often uses SAR thresholding | Planned; manual comparison not yet done |
| JRC Global Surface Water | No (it is an input) | Used only to separate permanent water |

## Executed

* **Event holdout** (two test events), and **leave-one-event-out over all 11 events** in the GRD domain (Phase 4.5 run).
* Every event is scored by a model that never saw it.
* API baseline: pooled IoU **0.27**. Best learned model: **0.47**, better in 11 of 11 events.

Details are in `PHASE_4_5_FLOOD_MODEL_EXPERIMENTS.md`.

## Not executed (blocker stated)

* **LOEO in the operational RTC domain.** The first run failed on a date-format bug (fixed); it must be re-run.
* **Whole-scene evaluation.** The API runs on whole scenes, and all evidence so far is on 512 × 512 chips. Split-based thresholding may behave better on whole scenes, where more tiles have a clear water/land contrast. This is untested, and is disclosed on the flood page.
* **EMS comparison** for Kerala 2018 and Assam 2022. Both case studies are registered as "ready to run" in the Historical events page.

## Conclusion

Independent validation is **partial**. The evidence is real and event-held-out, but it is in the training (GRD) domain and on chips, not in the operational domain on scenes. No claim of operational flood-mapping accuracy is made.
