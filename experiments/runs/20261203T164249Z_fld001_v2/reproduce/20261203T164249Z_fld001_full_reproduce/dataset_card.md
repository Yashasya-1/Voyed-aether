# Dataset card — Sen1Floods11 v1.1 hand-labelled chips (S1Hand, LabelHand)

* **Identifier / version:** `sen1floods11-handlabeled` / `0300ea7f239fbc12` (SHA-256 of file manifest)
* **Real or synthetic:** real observations
* **Source:** gs://sen1floods11/v1.1 (public HTTPS, MD5 verified)
* **Licence:** CC BY 4.0
* **Citation:** Bonafilia, D., Tellman, B., Anderson, T., Issenberg, E. (2020). Sen1Floods11: a georeferenced dataset to train and test deep learning flood algorithms for Sentinel-1. CVPR Workshops, 210–211.
* **Files:** 892 (732.0 MB); groups: 11
* **Spatial extent:** None (EPSG:4326, 10 m)
* **Temporal extent:** None
* **Variables:** VV dB, VH dB, label
* **Label definition:** -1 no data, 0 not water, 1 water

## Quality notes
* Labels from Sentinel-2 interpretation; the S1/S2 acquisitions are up to a few days apart.
* Event holdout split; chips of one event never appear in two splits.

## Provenance
```json
{
  "split": {
    "method": "event holdout",
    "train": [
      "Ghana",
      "Mekong",
      "Nigeria",
      "Pakistan",
      "Somalia",
      "Spain",
      "USA"
    ],
    "validation": [
      "Paraguay",
      "Sri-Lanka"
    ],
    "test": [
      "Bolivia",
      "India"
    ],
    "notes": []
  }
}
```
