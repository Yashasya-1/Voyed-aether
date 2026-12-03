# Phase 4.5 — Model Promotion Decision (FLD-001)

**Decision: NO PROMOTION. The API keeps its baseline method.** Decided on 3 Dec 2026, under the pre-registered criteria.

| Criterion | Status | Evidence |
|---|---|---|
| C1 Reproduction (logistic test IoU 0.566 ± 0.01, GRD) | **Pass** | Two independent GitHub runs gave identical results (0.566) |
| C2 Operational domain (trained and evaluated on PC RTC; ≥ 80 % of chips retrievable) | **Not met.** No RTC-domain candidate exists yet. | `fld001_v2` RTC stage not yet executed |
| C3 Beats the baseline in RTC LOEO, bootstrap interval above 0 | Not evaluated | depends on C2 |
| C4 ≥ baseline in 8 of 11 events, worst event ≥ baseline worst | Not evaluated | depends on C2 |
| C5 Area ratio within [0.75, 1.33] | Not evaluated in RTC (GRD test: 1.05) | depends on C2 |
| C6 Test events, RTC: IoU ≥ baseline + 0.10 | Not evaluated (GRD: +0.27) | depends on C2 |
| C7 Compute (≤ 2 s per 512² window; ≤ 150 MB extra) | Not measured for an RTC candidate | depends on C2 |
| C8 Provenance and safety (JSON/skops, SHA-256, schema, compatibility passes on operational input) | **Fails for the GRD model**: compatibility refuses RTC input | `check_compatibility` |

The GRD-trained logistic model is better than the baseline **in the GRD domain** by a wide margin. It nevertheless fails C2 and C8, because it was never shown to work on the data the API reads. Promoting it would be promoting an incompatible model, which the working rules forbid.

## Mechanism readiness (Demonstration F)

The promotion machinery works and is tested. A `model_promotion_decisions` row whose `evidence.all_pass` is false cannot be activated. Activation by anyone but a super-admin is refused. Exactly one model is active per engine, rollback restores the previous one, and both actions are audited. These are covered by RLS tests J14–J21 and by `test_phase45_models.py`.

## Next decision point

When the `phase45` workflow artifact is imported, `promotion.json` will evaluate C1–C8 for the RTC candidate. If all pass, a super-admin activates it through `POST /v1/earth-ai/deployments/AETHER-FLD-001/activate` (or the `activate_model` function). Otherwise this decision stands.
