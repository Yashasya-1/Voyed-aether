# AETHER-CHG-001 — Environmental Change Detection

Code: `engines/aether_engines/earth_ai/change.py`; job `change_detection` (Sentinel-2 L2A NDVI).

| Method | Use | Output |
|---|---|---|
| Index differencing | NDVI after − before; decrease/increase beyond mean ± kσ of the scene difference | difference raster, change masks, fractions |
| Seasonal guard | flags pairs more than 45 days apart in day of year | warning recorded with the result |
| Change vector analysis | magnitude over bands, Otsu threshold | change mask + direction |
| PCA change | minor components of the bi-temporal stack | components to inspect |
| Isolation Forest | anomaly ranking of per-pixel difference features | anomaly score; flagged share = contamination |
| Pettitt test | change point in a time series | index, K, approximate p-value |

Handled confounders: season (guard), cloud and shadow (SCL masks; abstain when < 20 % of pixels are valid in both images), misregistration (images must share a grid; otherwise they are aligned or rejected), sensor/illumination/atmosphere and resolution (listed with every result). Every result states that detected change is not by itself evidence of damage, and links the before/after scene IDs and dates.

Status: **experimental** — software tested on synthetic scenes (a planted decrease is detected; Pettitt finds a planted step; Isolation Forest ranks the planted change), not evaluated on labelled real change data.
