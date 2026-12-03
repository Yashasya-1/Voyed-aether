# Phase 4 — Training Data Architecture

Code: `engines/aether_engines/earth_ai/datasets.py`, `engines/aether_ingest/research_datasets.py`; database: `training_datasets`, `dataset_versions` (migration 0007).

## Versioning and provenance

* A **dataset version** is the first 16 hex digits of the SHA-256 of the sorted file manifest `(path, sha256)`. Any changed byte gives a new version, so a model card's `training_dataset = id@version` always names exact bytes.
* Each version records spatial extent (EPSG:4326), temporal extent, CRS, resolution, variables, label definition, quality notes, the split, and a provenance block (retrieval URL, recorded hashes). `card_markdown()` produces the dataset card.
* Downloads are integrity-checked: the Sen1Floods11 sample against SHA-256 values recorded on 2026-12-02; GCS objects against the bucket's MD5. A mismatch raises `IntegrityError` — data are never used unverified.
* `real_data` is a required flag; synthetic fixtures are labelled "SYNTHETIC (software testing only)" on their cards and are never written to `model_evaluations` with `real_data = true`.

## Leakage prevention (enforced in code)

| Split | Function | Rule |
|---|---|---|
| Group / event holdout | `group_split` | whole flood events (or stations, or scenes) belong to exactly one split; unknown groups raise; `assert_no_leakage` raises `LeakageError` on overlap or an empty test set |
| Temporal | `temporal_split` | time-ordered train < validation < test with an **embargo gap** after each boundary (default 3 days in ATM-001) |
| Spatial blocks | `spatial_block_split` | square blocks with a buffer of excluded pixels where blocks of different splits meet; documented as reducing, not removing, autocorrelation — used only for the within-scene demonstration and labelled "not independent" |

Neighbouring pixels of one scene are never randomly divided between training and test. The official Sen1Floods11 random split mixes chips of the same event across splits; Phase 4 does **not** use it and holds out whole events (default validation: Paraguay, Sri-Lanka; test: Bolivia, India).

Model selection uses validation groups only (`_selection` in the experiment output records the criterion); the test split is evaluated once.

## Quality, missing data and alignment

* Missing values stay `NaN`/masked; `missing_summary` reports counts. No gap filling.
* Label validation (`label_check`) rejects classes outside the declared set (Sen1Floods11: −1 no data, 0, 1).
* Coordinate transforms and spatial alignment use rasterio/PROJ (`raster.align_to`, `fusion.align`); temporal alignment selects the nearest acquisition within a tolerance and records the offset (`fusion.temporal_select`).
* Training samples are drawn per chip and per class (`stratified_pixel_sample`, default 1,000 pixels per class per chip) to bound memory; evaluation always uses every valid pixel of every test chip.

## Feature extraction

FLD-001 SAR features: VV dB, VH dB, VV−VH, Lee-filtered VV and VH, 5×5 local standard deviation of VH. ATM-001 features: raw forecast, sin/cos hour of day, sin/cos day of year (+ optional extra forecast variables).

## Generated datasets

| Dataset | Real | Status |
|---|---|---|
| `sen1floods11-sample@<hash>` | yes | built and registered (database seed) |
| `sen1floods11-handlabeled@<hash>` | yes | built by the Actions experiment when the bucket is reachable |
| ATM-001 station pairs | yes | built by the Actions experiment |
| synthetic fixtures | no | tests only |
