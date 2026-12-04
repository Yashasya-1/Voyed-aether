# v0.4.6 — Combined Validation (Phases 4.5 + 4.6)

Executed on 3 Dec 2026 in the build environment after the redesign was complete, as requested. Each area lists what was actually run, and what could not be.

| # | Area | Executed | Result | Not executed / blocker |
|---|---|---|---|---|
| 1 | All previous scientific engines | `pytest engines` (214), API engine endpoints (154), e2e Phase 2–4 checks | pass; no regression | Live-provider runs (sandbox has no access to the scientific providers) |
| 2 | Authentication and organisation security | RLS 125/125; API security regression (36); e2e auth, roles, isolation, 404 on another organisation's result | pass | Production Supabase |
| 3 | Durable background processing | J01–J13; API retry, interruption, cancellation and de-duplication tests | pass | Production (legacy mode until upgrade SQL is applied) |
| 4 | Model activation and rollback | J14–J21; API activation and compatibility tests | pass; **no model activated in reality** (no passing decision) | — |
| 5 | Frontend and backend integration | e2e 144/144 through the real bridge | pass | — |
| 6 | Complete user workflows | sign-in → Overview → wizard → job lifecycle → results page → report (synthetic fixture) → sign-out | pass | Completed real-data analysis (providers blocked) |
| 7 | Live deployment functionality | sign-in page reachable at v0.4.1 | partial | v0.4.6 deploy and `prod_smoke.mjs`: **owner** |
| 8 | Responsive design and accessibility | 18 pages × 3 viewports; axe WCAG 2.2 AA in dark and light | 0 overflow, 0 violations | Screen reader, 400 % zoom |
| 9 | Performance and resources | JS per route before/after; API idle RSS 152 MB; job peaks about 400 MB (Phase 4) | landing page −53 % JS | Production timings |
| 10 | Scientific accuracy and transparency | Capability matrix matches the evidence; data-class badges; promotion decision documented; `phase45` live run imported (ATM, HTW and FLD GRD results) | consistent; ATM error now shown on results | FLD RTC and FIR re-run (script bugs fixed) |

**Rule checks:** no model was activated without passing criteria; nothing was deployed to production by the development environment; no data were fabricated (the only synthetic values are a labelled UI fixture inside the test double); no CORS, auth or RLS rule was weakened; no keep-alive traffic is used; no paid service was activated.

Verdicts: [Phase 4.5](phase4_5/PHASE_4_5_FINAL_VERDICT.md) · [Phase 4.6](phase4_6/UI_UX_FINAL_VERDICT.md).
