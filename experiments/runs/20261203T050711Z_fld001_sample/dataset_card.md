# Dataset card — Sen1Floods11 official sample chip Spain_7370579

* **Identifier / version:** `sen1floods11-sample` / `e7f040d39ee93788` (SHA-256 of file manifest)
* **Real or synthetic:** real observations
* **Source:** github.com/cloudtostreet/Sen1Floods11 (sample/)
* **Licence:** CC BY 4.0
* **Citation:** Bonafilia, D., Tellman, B., Anderson, T., Issenberg, E. (2020). Sen1Floods11: a georeferenced dataset to train and test deep learning flood algorithms for Sentinel-1. CVPR Workshops, 210–211.
* **Files:** 3 (3.8 MB); groups: 1
* **Spatial extent:** [-0.7819, 38.0828, -0.7359, 38.1288] (EPSG:4326, 10 m (resampled grid 8.98e-5°))
* **Temporal extent:** ['2019-09-17']
* **Variables:** S1 VV dB, S1 VH dB, S2 L1C B1–B12, hand label
* **Label definition:** -1 no data, 0 not water, 1 water (hand-labelled from Sentinel-2; includes permanent water)

## Quality notes
* Single chip, single event (Spain, Sept 2019 DANA floods): no generalisation can be inferred.
* S2 is Level-1C top-of-atmosphere reflectance without a QA band.

## Provenance
```json
{
  "retrieved_from": "https://raw.githubusercontent.com/cloudtostreet/Sen1Floods11/master",
  "sha256": {
    "s1": "6c24bf791372da5e93450195eac8d676a7ef917884dfb479dafe4a565543b19a",
    "s2": "16e997e6a7159fa11160faf00591da763eb37ac82faf806f7fe733991944a048",
    "label": "b81224e01540b262faffd82cb42762c3c77df2ba084a5fb82d49bae421dd12d4"
  }
}
```
