# Addendum to this report (added after the run)

`report.md` and `results.json` in this folder are the unmodified output of the GitHub Actions run.

**Demo A/G, event holdout.** The report lists `selected_on_validation: sar_otsu_vh_raw` with test IoU 0.739. That method abstained on 87 of 109 validation chips and 69 of 83 test chips (17 % test coverage), so its IoU was computed on easy, bimodal chips only. It is not comparable with methods that map every chip.

The selection rule has since been corrected. A method may be the default only if it maps at least 90 % of validation chips, and abstaining methods are compared on the same chips. Under the corrected rule:
* The selected method is logistic regression, with test IoU 0.566 (95 % CI 0.48–0.63) at 100 % coverage.
* On the 14 test chips that unfiltered-VH Otsu did map, logistic regression scored 0.802, against 0.739 for Otsu.

See `docs/phase4/PHASE_4_EVENT_HOLDOUT_RESULTS.md` and `experiments/runs/20261203T033734Z_fld001_full/reanalysis.json` (figures in `plots/reanalysis/`; the original figures are unchanged).

**Demo B.** (Third run `20261203T050710Z`: the NODD download worked, but the run asked for 2026 files that do not exist because ISD stopped in Aug 2025; periods now end on 23 Aug 2025.) The demo was blocked because NOAA retired direct ISD-Lite downloads from www.ncei.noaa.gov (HTTP 301 to the NOAA Open Data Dissemination bucket on AWS). The downloader now reads `noaa-isd-pds.s3.amazonaws.com/isd-lite/data/…`, with NCEI kept as a fallback. Demo B needs to be re-run.

**connectivity.json** is empty because the workflow passed `--json` with no path. This is fixed in the workflow.
