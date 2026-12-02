# Phase 3 — Asset Registry

## Capabilities (implemented and tested)

| Capability | Where | Evidence |
|---|---|---|
| Register manually (7-step wizard) | `/infrastructure/new`, `POST /v1/infrastructure/assets` | API tests; e2e "P3 register polygon asset"; browser screenshots p3-08/09 |
| Pick coordinates on the globe, search places, enter lat/lon | `GeometryPicker` (Cesium, Natural Earth, no ion) | screenshot p3-09 (point placed by click) |
| Draw lines, polygons, bounding boxes | `GeometryPicker` modes point / line / polygon / bbox | vitest `toGeometry` |
| Upload a boundary (GeoJSON, KML/KMZ, GeoPackage) | wizard step 2 (validated server-side, dry run) | API import tests |
| Bulk import (CSV, GeoJSON, KML, KMZ, GeoPackage) | Terrestrial page → Import; `POST /v1/infrastructure/import` | engine + API + e2e multipart tests |
| Edit general fields and geometry | Asset → Overview → Edit; `PATCH /assets/{id}` | API tests |
| Edit engineering specifications with provenance | Asset → Engineering; `PUT /assets/{id}/parameters` | API tests |
| Groups | `/infrastructure/groups`; `POST /groups`, `POST /groups/{id}/members` | API tests, RLS Q24 |
| Monitoring priority (1–4) and criticality (1–5) | asset fields | — |
| Search and filter (name/identifier, category, status, group, priority, domain) | `GET /assets` | API tests |
| Archive and restore | `POST /assets/{id}/archive[?restore=true]` | API + e2e |
| Asset history | `asset_audit_log` (database triggers) → Asset → Historical | RLS Q13; API tests |
| Export (GeoJSON, JSON, parameters CSV with provenance) | `GET /assets/{id}/export` | API tests |
| Map with clustering; select an asset to open it | `/infrastructure` overview; dashboard globe | screenshot p3-01 |

## Geometry

Supported: Point, LineString, MultiLineString, Polygon, MultiPolygon and bounding box. Spacecraft use `orbit` with no geography. Geometries are stored in `infrastructure_assets.geometry` as `geography(Geometry, 4326)`. The Phase 1 `location` column is kept as the representative point (`ST_PointOnSurface`), maintained by a trigger so the Phase 1 views and dashboard keep working.

Validation (AETHER-GEO-001 `parse_geometry`):

- longitude must be within ±180 and latitude within ±90, with a hint when the two look swapped;
- the geometry must be valid (self-intersecting polygons are rejected with the reason; nothing is repaired);
- at most 20,000 vertices;
- no antimeridian crossing (RFC 7946 asks producers to split such geometries);
- the geometry kind must be one the type allows (for example, a telecom tower must be a point).

## Import limits

| Limit | Value |
|---|---|
| File size | 5 MB (also enforced by the web bridge) |
| Features | 1,000 (`IMPORT_MAX_FEATURES`) |
| Vertices per feature | 20,000 |
| KMZ uncompressed | 20 MB (zip-bomb guard) |
| KML parsing | `defusedxml` blocks external entities and entity expansion (tested with a billion-laughs payload) |
| GeoPackage | read-only SQLite; layer names from the file are quoted and escaped (tested with a hostile table name); the CRS must be defined; features are reprojected to EPSG:4326 |
| GeoJSON | must be WGS-84 (RFC 7946); any other `crs` member is refused |

Rows are validated one by one. Invalid rows are reported with a reason and never repaired, and a dry run is offered first. Engineering parameters are not imported from geographic files; they are added per asset with provenance.

## Transactional registration

`public.register_asset(asset, parameters, spacecraft, element_set, thresholds, monitoring)` is `SECURITY INVOKER`, so the caller's RLS applies. It inserts everything in one transaction. RLS test Q28 shows that a parameter violating a constraint leaves no asset behind, and Q29 shows that targeting another organisation fails.

## Identifiers

- `id` is a UUID primary key.
- `asset_code` is optional and unique per organisation; duplicates return `409 duplicate`.
- A NORAD catalogue number is unique per organisation.
