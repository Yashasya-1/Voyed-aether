"""AETHER-GEO-001 — geospatial intelligence engine (v0.1.0).

Conventions (enforced, not assumed):
* Input/output geometries are GeoJSON-like, lon/lat on the WGS-84 ellipsoid (EPSG:4326), x = longitude.
* Distances, lengths and areas are geodesic on WGS-84 (pyproj.Geod, Karney 2013) — never Euclidean in degrees.
* Buffers and proximity use a local azimuthal-equidistant projection centred on the geometry, where distances from
  the centre are true; geometries larger than MAX_LOCAL_EXTENT_KM are refused for those operations.
* Planar predicates (intersects, contains) are evaluated on lon/lat coordinates; edges are treated as straight
  lines in lon/lat. This matches GeoJSON (RFC 7946) semantics and is adequate for asset-scale geometries.
* Geometries crossing the antimeridian are rejected (RFC 7946 §3.1.9 asks producers to split them).
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from pyproj import CRS, Geod, Transformer
from shapely import STRtree
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box, mapping, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform as shp_transform
from shapely.validation import explain_validity

ENGINE = {"id": "AETHER-GEO-001", "version": "0.1.0"}
GEOD = Geod(ellps="WGS84")
MAX_VERTICES = 20_000
MAX_LOCAL_EXTENT_KM = 2_000.0
ALLOWED_TYPES = {"Point", "LineString", "MultiLineString", "Polygon", "MultiPolygon"}


class GeometryError(ValueError):
    pass


# ----------------------------------------------------------------------------- validation
def validate_lonlat(lon: float, lat: float) -> tuple[float, float]:
    try:
        lon, lat = float(lon), float(lat)
    except (TypeError, ValueError):
        raise GeometryError("coordinates must be numbers") from None
    if not (math.isfinite(lon) and math.isfinite(lat)):
        raise GeometryError("coordinates must be finite")
    if not -90.0 <= lat <= 90.0:
        raise GeometryError(f"latitude {lat} outside [-90, 90] (did you swap latitude and longitude?)")
    if not -180.0 <= lon <= 180.0:
        raise GeometryError(f"longitude {lon} outside [-180, 180]")
    return lon, lat


def _coords(g: BaseGeometry) -> Iterable[tuple[float, float]]:
    if isinstance(g, Point):
        yield from g.coords
    elif hasattr(g, "geoms"):
        for p in g.geoms:
            yield from _coords(p)
    elif isinstance(g, Polygon):
        yield from g.exterior.coords
        for r in g.interiors:
            yield from r.coords
    else:
        yield from g.coords


def parse_geometry(obj: dict | BaseGeometry, max_vertices: int = MAX_VERTICES) -> BaseGeometry:
    """Parse and validate a GeoJSON geometry (or Feature). Never silently repairs invalid input."""
    if isinstance(obj, BaseGeometry):
        g = obj
    else:
        if not isinstance(obj, dict):
            raise GeometryError("geometry must be a GeoJSON object")
        if obj.get("type") == "Feature":
            obj = obj.get("geometry") or {}
        if obj.get("type") not in ALLOWED_TYPES:
            raise GeometryError(f"unsupported geometry type {obj.get('type')!r}; allowed: {sorted(ALLOWED_TYPES)}")
        try:
            g = shape(obj)
        except Exception as exc:  # noqa: BLE001 — shapely raises several types for malformed coordinates
            raise GeometryError(f"malformed coordinates: {exc}") from None
    if g.is_empty:
        raise GeometryError("geometry is empty")
    n = 0
    xs = []
    for x, y, *_ in _coords(g):
        validate_lonlat(x, y)
        xs.append(x)
        n += 1
        if n > max_vertices:
            raise GeometryError(f"geometry exceeds {max_vertices} vertices; simplify it before upload")
    if xs and max(xs) - min(xs) > 180:
        raise GeometryError("geometry spans more than 180° of longitude (antimeridian crossing); split it at ±180°")
    if not g.is_valid:
        raise GeometryError(f"invalid geometry: {explain_validity(g)}")
    if g.has_z:
        g = shp_transform(lambda x, y, z=None: (x, y), g)
    return g


def bbox_geometry(west: float, south: float, east: float, north: float) -> Polygon:
    validate_lonlat(west, south)
    validate_lonlat(east, north)
    if west >= east or south >= north:
        raise GeometryError("bounding box must satisfy west < east and south < north (no antimeridian crossing)")
    return box(west, south, east, north)


def geometry_kind(g: BaseGeometry) -> str:
    return {"Point": "point", "LineString": "line", "MultiLineString": "line", "Polygon": "polygon",
            "MultiPolygon": "multipolygon"}[g.geom_type]


# ----------------------------------------------------------------------------- CRS
def transform_coords(xs: Sequence[float], ys: Sequence[float], src: str | int, dst: str | int) -> tuple[np.ndarray, np.ndarray]:
    tr = Transformer.from_crs(CRS.from_user_input(src), CRS.from_user_input(dst), always_xy=True)
    x, y = tr.transform(np.asarray(xs, float), np.asarray(ys, float))
    return np.asarray(x), np.asarray(y)


def transform_geometry(g: BaseGeometry, src: str | int, dst: str | int) -> BaseGeometry:
    tr = Transformer.from_crs(CRS.from_user_input(src), CRS.from_user_input(dst), always_xy=True)
    return shp_transform(tr.transform, g)


def utm_epsg(lon: float, lat: float) -> int:
    zone = int((lon + 180) // 6) + 1
    return (32600 if lat >= 0 else 32700) + min(zone, 60)


def local_aeqd(lon: float, lat: float) -> CRS:
    return CRS.from_proj4(f"+proj=aeqd +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m +no_defs")


def _to_local(g: BaseGeometry, centre: Point | None = None) -> tuple[BaseGeometry, Transformer, Point]:
    c = centre or g.centroid
    crs = local_aeqd(c.x, c.y)
    fwd = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    inv = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    gl = shp_transform(fwd.transform, g)
    minx, miny, maxx, maxy = gl.bounds
    if max(maxx - minx, maxy - miny) / 1000 > MAX_LOCAL_EXTENT_KM:
        raise GeometryError(f"geometry extent exceeds {MAX_LOCAL_EXTENT_KM:.0f} km; operation not supported at this scale")
    return gl, inv, c


# ----------------------------------------------------------------------------- measurements (geodesic)
def distance_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    validate_lonlat(lon1, lat1)
    validate_lonlat(lon2, lat2)
    return float(GEOD.inv(lon1, lat1, lon2, lat2)[2])


def length_m(g: BaseGeometry) -> float:
    return float(abs(GEOD.geometry_length(g)))


def area_m2(g: BaseGeometry) -> float:
    if g.geom_type not in ("Polygon", "MultiPolygon"):
        return 0.0
    return float(abs(GEOD.geometry_area_perimeter(g)[0]))


def measure(g: BaseGeometry) -> dict[str, Any]:
    c = g.centroid if g.geom_type != "Point" else g
    minx, miny, maxx, maxy = g.bounds
    return {"kind": geometry_kind(g), "centroid": [c.x, c.y], "bbox": [minx, miny, maxx, maxy],
            "length_m": round(length_m(g), 3) if g.geom_type in ("LineString", "MultiLineString") else None,
            "perimeter_m": round(length_m(g.boundary), 3) if g.geom_type in ("Polygon", "MultiPolygon") else None,
            "area_m2": round(area_m2(g), 3) if g.geom_type in ("Polygon", "MultiPolygon") else None,
            "method": "geodesic on WGS-84 (pyproj.Geod, Karney 2013)"}


def distance_to_geometry_m(lon: float, lat: float, g: BaseGeometry) -> float:
    """Shortest distance from a point to a geometry (0 if inside), computed in an AEQD projection centred on the point,
    in which distances from the centre are true. Accurate to well under 0.1 % for distances below ~1,000 km."""
    validate_lonlat(lon, lat)
    p = Point(lon, lat)
    if g.geom_type in ("Polygon", "MultiPolygon") and g.covers(p):
        return 0.0
    crs = local_aeqd(lon, lat)
    fwd = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    gl = shp_transform(fwd.transform, g)
    return float(Point(0, 0).distance(gl))


def buffer(g: BaseGeometry, distance: float, resolution: int = 16) -> BaseGeometry:
    if not 0 < distance <= 500_000:
        raise GeometryError("buffer distance must be in (0, 500 km]")
    gl, inv, _ = _to_local(g)
    return shp_transform(inv.transform, gl.buffer(distance, resolution))


def point_in_polygon(lon: float, lat: float, poly: BaseGeometry) -> bool:
    validate_lonlat(lon, lat)
    return bool(poly.covers(Point(lon, lat)))


def overlap(asset: BaseGeometry, hazard: BaseGeometry) -> dict[str, Any]:
    """Spatial overlap between an asset geometry and a hazard footprint, geodesic areas/lengths."""
    inter = asset.intersection(hazard)
    out = {"intersects": not inter.is_empty, "intersection_kind": None if inter.is_empty else inter.geom_type}
    if asset.geom_type in ("Polygon", "MultiPolygon"):
        a, ai = area_m2(asset), area_m2(inter) if not inter.is_empty else 0.0
        out |= {"asset_area_m2": a, "overlap_area_m2": ai, "overlap_fraction": (ai / a) if a else None}
    elif asset.geom_type in ("LineString", "MultiLineString"):
        L = length_m(asset)
        li = length_m(inter) if not inter.is_empty and inter.geom_type in ("LineString", "MultiLineString", "GeometryCollection") else 0.0
        out |= {"asset_length_m": L, "overlap_length_m": li, "overlap_fraction": (li / L) if L else None}
    else:
        out |= {"overlap_fraction": 1.0 if not inter.is_empty else 0.0}
    return out


# ----------------------------------------------------------------------------- sampling extended assets
def sample_points(g: BaseGeometry, spacing_m: float = 10_000, max_points: int = 25) -> list[tuple[float, float]]:
    """Representative sampling locations for exposure along/inside a geometry.

    Points → the point. Lines → geodesically equally spaced points including both ends. Polygons → representative
    point plus a regular grid (local AEQD) clipped to the polygon. Spacing is enlarged automatically so the count stays
    ≤ max_points (the effective spacing is reported by `sampling_description`)."""
    if g.geom_type == "Point":
        return [(g.x, g.y)]
    if g.geom_type in ("LineString", "MultiLineString"):
        lines = list(g.geoms) if hasattr(g, "geoms") else [g]
        total = sum(length_m(ln) for ln in lines)
        n = int(min(max_points, max(2, math.ceil(total / spacing_m) + 1)))
        pts: list[tuple[float, float]] = []
        gl, inv, _ = _to_local(g)
        lls = list(gl.geoms) if hasattr(gl, "geoms") else [gl]
        tot_local = sum(x.length for x in lls)
        for i in range(n):
            d = tot_local * i / (n - 1)
            acc = 0.0
            for ln in lls:
                if d <= acc + ln.length or ln is lls[-1]:
                    p = ln.interpolate(min(d - acc, ln.length))
                    pts.append(inv.transform(p.x, p.y))
                    break
                acc += ln.length
        return [(float(x), float(y)) for x, y in pts]
    gl, inv, _ = _to_local(g)
    rp = g.representative_point()
    pts = [(rp.x, rp.y)]
    minx, miny, maxx, maxy = gl.bounds
    step = spacing_m
    while True:
        xs = np.arange(minx + step / 2, maxx, step)
        ys = np.arange(miny + step / 2, maxy, step)
        cand = [(x, y) for x in xs for y in ys if gl.contains(Point(x, y))]
        if len(cand) + 1 <= max_points:
            break
        step *= 1.5
    pts += [tuple(map(float, inv.transform(x, y))) for x, y in cand]
    return pts


def sampling_description(g: BaseGeometry, pts: list[tuple[float, float]]) -> str:
    if g.geom_type == "Point":
        return "single point"
    if g.geom_type in ("LineString", "MultiLineString"):
        return f"{len(pts)} geodesically equidistant points along {length_m(g) / 1000:.2f} km"
    return f"representative point + {len(pts) - 1} grid points inside {area_m2(g) / 1e6:.3f} km²"


# ----------------------------------------------------------------------------- spatial index & proximity
@dataclass
class IndexedItem:
    id: str
    geometry: BaseGeometry
    properties: dict


class SpatialIndex:
    """STR-tree over lon/lat envelopes; exact distances are then computed geodesically."""

    def __init__(self, items: Sequence[IndexedItem]):
        self.items = list(items)
        self.tree = STRtree([i.geometry for i in self.items])

    def within(self, lon: float, lat: float, radius_m: float) -> list[tuple[IndexedItem, float]]:
        validate_lonlat(lon, lat)
        dlat = radius_m / 110_574.0
        dlon = radius_m / max(1.0, 111_320.0 * math.cos(math.radians(min(abs(lat) + dlat, 89.9))))
        cand = self.tree.query(box(lon - dlon, lat - dlat, lon + dlon, lat + dlat))
        out = []
        for idx in cand:
            it = self.items[int(idx)]
            d = distance_to_geometry_m(lon, lat, it.geometry)
            if d <= radius_m:
                out.append((it, d))
        return sorted(out, key=lambda t: t[1])

    def intersecting(self, g: BaseGeometry) -> list[IndexedItem]:
        return [self.items[int(i)] for i in self.tree.query(g, predicate="intersects")]


def proximity(asset: BaseGeometry, points: Sequence[tuple[float, float, dict]], radius_m: float) -> list[dict]:
    """Points (e.g. FIRMS detections) within radius of an asset geometry, nearest first, geodesic distances."""
    if radius_m <= 0 or radius_m > 500_000:
        raise GeometryError("radius must be in (0, 500 km]")
    out = []
    for lon, lat, props in points:
        d = distance_to_geometry_m(lon, lat, asset)
        if d <= radius_m:
            out.append({"longitude": lon, "latitude": lat, "distance_m": round(d, 1), **props})
    return sorted(out, key=lambda r: r["distance_m"])


# ----------------------------------------------------------------------------- rasters
def raster_sample(path: str, points: Sequence[tuple[float, float]], band: int = 1) -> list[float | None]:
    """Nearest-cell values of a raster at lon/lat points (CRS-aware). Nodata → None."""
    import rasterio
    with rasterio.open(path) as ds:
        xs, ys = transform_coords([p[0] for p in points], [p[1] for p in points], "EPSG:4326", ds.crs.to_string())
        vals = []
        for v in ds.sample(list(zip(xs, ys, strict=True)), indexes=band, masked=True):
            x = v[0]
            vals.append(None if np.ma.is_masked(x) or (isinstance(x, float) and math.isnan(x)) else float(x))
        return vals


def zonal_stats(path: str, polygon: BaseGeometry, band: int = 1, all_touched: bool = False,
                categorical: bool = False, max_pixels: int = 4_000_000) -> dict[str, Any]:
    """Statistics of raster cells whose centres fall in the polygon (or all touched). Geometry is reprojected to the
    raster CRS first. Categorical mode returns a class histogram (percent of valid cells)."""
    import rasterio
    from rasterio.mask import mask as rmask
    with rasterio.open(path) as ds:
        gp = transform_geometry(polygon, "EPSG:4326", ds.crs.to_string()) if ds.crs and ds.crs.to_epsg() != 4326 else polygon
        minx, miny, maxx, maxy = gp.bounds
        est = ((maxx - minx) / abs(ds.res[0])) * ((maxy - miny) / abs(ds.res[1]))
        if est > max_pixels:
            raise GeometryError(f"zonal statistics would read ~{est:,.0f} pixels (limit {max_pixels:,})")
        arr, _ = rmask(ds, [mapping(gp)], crop=True, all_touched=all_touched, indexes=band, filled=False)
        v = arr.compressed().astype(float)
        v = v[np.isfinite(v)]
        out: dict[str, Any] = {"valid_pixels": int(v.size), "total_pixels": int(arr.size), "pixel_size": [abs(ds.res[0]), abs(ds.res[1])],
                               "crs": ds.crs.to_string(), "rule": "all touched" if all_touched else "cell centre inside polygon"}
        if not v.size:
            return out | {"note": "no valid cells inside the polygon"}
        if categorical:
            cls, cnt = np.unique(v.astype(int), return_counts=True)
            out["class_pct"] = {int(c): round(100 * n / v.size, 2) for c, n in zip(cls, cnt, strict=True)}
        else:
            out |= {"min": float(v.min()), "max": float(v.max()), "mean": float(v.mean()), "median": float(np.median(v)),
                    "std": float(v.std(ddof=0))}
        return out


def raster_to_vector(path: str, polygon: BaseGeometry, threshold: float, above: bool = True, band: int = 1) -> dict:
    """Vectorise raster cells exceeding a threshold inside a polygon (e.g. flooded/burnt cells) → GeoJSON in EPSG:4326."""
    import rasterio
    from rasterio.features import shapes
    from rasterio.mask import mask as rmask
    with rasterio.open(path) as ds:
        gp = transform_geometry(polygon, "EPSG:4326", ds.crs.to_string())
        arr, tr = rmask(ds, [mapping(gp)], crop=True, indexes=band, filled=False)
        sel = (arr > threshold) if above else (arr < threshold)
        sel = np.ma.filled(sel, False).astype("uint8")
        polys = [shape(geom) for geom, val in shapes(sel, mask=sel.astype(bool), transform=tr) if val == 1]
        if not polys:
            return {"type": "MultiPolygon", "coordinates": []}
        mp = MultiPolygon([p for g in polys for p in (g.geoms if hasattr(g, "geoms") else [g])])
        return mapping(transform_geometry(mp, ds.crs.to_string(), "EPSG:4326"))


def slope_horn(dem: np.ndarray, dx_m: float, dy_m: float) -> np.ndarray:
    """Slope (degrees) by Horn (1981) 3×3 finite differences. Edge cells are NaN. dx/dy are cell sizes in metres."""
    z = np.asarray(dem, dtype=float)
    out = np.full(z.shape, np.nan)
    if z.shape[0] < 3 or z.shape[1] < 3:
        return out
    a, b, c = z[:-2, :-2], z[:-2, 1:-1], z[:-2, 2:]
    d, f = z[1:-1, :-2], z[1:-1, 2:]
    g, h, i = z[2:, :-2], z[2:, 1:-1], z[2:, 2:]
    dzdx = ((c + 2 * f + i) - (a + 2 * d + g)) / (8 * dx_m)
    dzdy = ((g + 2 * h + i) - (a + 2 * b + c)) / (8 * dy_m)
    out[1:-1, 1:-1] = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))
    return out


def geographic_cell_size_m(res_deg_x: float, res_deg_y: float, lat: float) -> tuple[float, float]:
    """Metres per cell for a lon/lat raster at latitude `lat` (WGS-84 meridian/prime-vertical radii)."""
    a, e2 = 6378137.0, 0.00669437999014
    s = math.sin(math.radians(lat))
    n = a / math.sqrt(1 - e2 * s * s)
    m = a * (1 - e2) / (1 - e2 * s * s) ** 1.5
    return abs(res_deg_x) * math.radians(1) * n * math.cos(math.radians(lat)), abs(res_deg_y) * math.radians(1) * m


def terrain_from_dem(path: str, g: BaseGeometry, max_pixels: int = 2_000_000) -> dict[str, Any]:
    """Elevation and slope statistics over a geometry (buffered 100 m for points/lines) from a DEM raster."""
    import rasterio
    from rasterio.mask import mask as rmask
    area = g if g.geom_type in ("Polygon", "MultiPolygon") else buffer(g, 100.0)
    with rasterio.open(path) as ds:
        gp = transform_geometry(area, "EPSG:4326", ds.crs.to_string())
        minx, miny, maxx, maxy = gp.bounds
        if ((maxx - minx) / abs(ds.res[0])) * ((maxy - miny) / abs(ds.res[1])) > max_pixels:
            raise GeometryError("DEM window too large for terrain analysis")
        arr, _ = rmask(ds, [mapping(gp)], crop=True, filled=False, indexes=1)
        z = np.ma.filled(arr.astype(float), np.nan)
        if ds.crs.is_geographic:
            dx, dy = geographic_cell_size_m(ds.res[0], ds.res[1], g.centroid.y)
        else:
            dx, dy = abs(ds.res[0]), abs(ds.res[1])
        sl = slope_horn(z, dx, dy)
        zv, sv = z[np.isfinite(z)], sl[np.isfinite(sl)]
        return {"elevation_m": {"min": float(zv.min()), "max": float(zv.max()), "mean": float(zv.mean())} if zv.size else None,
                "slope_deg": {"mean": float(sv.mean()), "p90": float(np.percentile(sv, 90)), "max": float(sv.max())} if sv.size else None,
                "cell_size_m": [round(dx, 2), round(dy, 2)], "method": "Horn (1981) slope; geodesic cell sizes", "dem_crs": ds.crs.to_string()}


def to_geojson(g: BaseGeometry) -> dict:
    return mapping(g)


__all__ = ["ENGINE", "GeometryError", "IndexedItem", "LineString", "SpatialIndex", "area_m2", "bbox_geometry", "buffer",
           "distance_m", "distance_to_geometry_m", "geometry_kind", "length_m", "measure", "overlap", "parse_geometry",
           "point_in_polygon", "proximity", "raster_sample", "raster_to_vector", "sample_points", "slope_horn",
           "terrain_from_dem", "to_geojson", "transform_coords", "transform_geometry", "utm_epsg", "validate_lonlat",
           "zonal_stats"]
