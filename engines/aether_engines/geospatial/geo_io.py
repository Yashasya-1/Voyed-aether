"""Bounded, validating readers for asset import files: CSV, GeoJSON, KML/KMZ, GeoPackage.

Every reader returns (records, errors). A record is {"row", "name", "category", "geometry" (GeoJSON, EPSG:4326),
"properties"}. Errors are per row/feature with a reason. Nothing is repaired or guessed: an invalid geometry, a missing
name or an unknown CRS produces an error for that row, and the caller decides whether to import the valid rows.
"""
from __future__ import annotations

import csv
import io
import json
import os
import sqlite3
import struct
import tempfile
import zipfile
from typing import Any

from shapely import wkb as shp_wkb
from shapely import wkt as shp_wkt
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon, mapping

from .geo001 import GeometryError, parse_geometry, transform_geometry

LIMITS = {"max_bytes": 5 * 1024 * 1024, "max_features": 1000, "max_vertices_per_feature": 20_000, "max_kmz_uncompressed": 20 * 1024 * 1024}
FORMATS = ("csv", "geojson", "kml", "kmz", "gpkg")


class ImportFileError(ValueError):
    pass


def _check_size(data: bytes) -> None:
    if len(data) > LIMITS["max_bytes"]:
        raise ImportFileError(f"file is {len(data) / 1e6:.1f} MB; limit is {LIMITS['max_bytes'] / 1e6:.0f} MB")
    if not data:
        raise ImportFileError("file is empty")


def _record(row: int, name: Any, category: Any, geom, props: dict, errors: list) -> dict | None:
    name = str(name or "").strip()
    if not name:
        errors.append({"row": row, "error": "missing name"})
        return None
    if len(name) > 200:
        errors.append({"row": row, "error": "name longer than 200 characters"})
        return None
    try:
        g = parse_geometry(geom, LIMITS["max_vertices_per_feature"]) if geom is not None else None
    except GeometryError as exc:
        errors.append({"row": row, "name": name, "error": str(exc)})
        return None
    return {"row": row, "name": name, "category": (str(category).strip() or None) if category else None,
            "geometry": mapping(g) if g is not None else None, "properties": props}


# ----------------------------------------------------------------------------- CSV
CSV_GEOMETRY_COLUMNS = ("latitude/longitude", "wkt")


def read_csv(data: bytes) -> tuple[list[dict], list[dict]]:
    """Columns: name (required), category, latitude + longitude **or** wkt (EPSG:4326), plus optional
    asset_code, description, elevation_m, criticality, operational_status, monitoring_priority, group."""
    _check_size(data)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ImportFileError("CSV must be UTF-8 encoded") from None
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or "name" not in [f.strip().lower() for f in reader.fieldnames]:
        raise ImportFileError("CSV needs a header row with at least a 'name' column")
    recs, errs = [], []
    for i, raw in enumerate(reader, start=2):
        if i - 1 > LIMITS["max_features"]:
            raise ImportFileError(f"more than {LIMITS['max_features']} rows")
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
        geom = None
        try:
            if row.get("wkt"):
                geom = shp_wkt.loads(row["wkt"])
            elif row.get("latitude") or row.get("longitude"):
                if not (row.get("latitude") and row.get("longitude")):
                    raise GeometryError("both latitude and longitude are required")
                geom = Point(float(row["longitude"]), float(row["latitude"]))
        except (ValueError, GeometryError) as exc:
            errs.append({"row": i, "name": row.get("name"), "error": f"geometry: {exc}"})
            continue
        props = {k: v for k, v in row.items() if k not in ("name", "category", "latitude", "longitude", "wkt") and v != ""}
        r = _record(i, row.get("name"), row.get("category"), geom, props, errs)
        if r:
            recs.append(r)
    return recs, errs


# ----------------------------------------------------------------------------- GeoJSON
def read_geojson(data: bytes) -> tuple[list[dict], list[dict]]:
    _check_size(data)
    try:
        obj = json.loads(data.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ImportFileError(f"not valid GeoJSON: {exc}") from None
    crs = obj.get("crs") if isinstance(obj, dict) else None
    if crs and "4326" not in json.dumps(crs) and "CRS84" not in json.dumps(crs):
        raise ImportFileError("GeoJSON must use WGS-84 lon/lat (RFC 7946); reproject the file first")
    if isinstance(obj, dict) and obj.get("type") == "FeatureCollection":
        feats = obj.get("features") or []
    elif isinstance(obj, dict) and obj.get("type") == "Feature":
        feats = [obj]
    else:
        raise ImportFileError("expected a FeatureCollection or Feature")
    if len(feats) > LIMITS["max_features"]:
        raise ImportFileError(f"more than {LIMITS['max_features']} features")
    recs, errs = [], []
    for i, f in enumerate(feats, start=1):
        props = dict(f.get("properties") or {})
        r = _record(i, props.pop("name", None), props.pop("category", None), f.get("geometry"), props, errs)
        if r:
            recs.append(r)
    return recs, errs


# ----------------------------------------------------------------------------- KML / KMZ
def _kml_coords(text: str | None) -> list[tuple[float, float]]:
    pts = []
    for tok in (text or "").split():
        parts = tok.split(",")
        if len(parts) < 2:
            raise GeometryError(f"bad KML coordinate tuple {tok!r}")
        pts.append((float(parts[0]), float(parts[1])))
    return pts


def _kml_geometry(el, ns: str):
    tag = el.tag.split("}")[-1]
    q = lambda n: f"{{{ns}}}{n}" if ns else n  # noqa: E731
    if tag == "Point":
        return Point(_kml_coords(el.findtext(q("coordinates")))[0])
    if tag == "LineString":
        return LineString(_kml_coords(el.findtext(q("coordinates"))))
    if tag == "Polygon":
        outer = _kml_coords(el.findtext(f"{q('outerBoundaryIs')}/{q('LinearRing')}/{q('coordinates')}"))
        inner = [_kml_coords(r.findtext(q("coordinates"))) for r in el.findall(f"{q('innerBoundaryIs')}/{q('LinearRing')}")]
        return Polygon(outer, inner)
    if tag == "MultiGeometry":
        parts = [_kml_geometry(c, ns) for c in el if c.tag.split("}")[-1] in ("Point", "LineString", "Polygon", "MultiGeometry")]
        kinds = {p.geom_type for p in parts}
        if kinds <= {"Polygon", "MultiPolygon"}:
            return MultiPolygon([q2 for p in parts for q2 in (p.geoms if hasattr(p, "geoms") else [p])])
        if kinds <= {"LineString", "MultiLineString"}:
            return MultiLineString([q2 for p in parts for q2 in (p.geoms if hasattr(p, "geoms") else [p])])
        raise GeometryError("mixed-type MultiGeometry is not supported; split it into separate placemarks")
    raise GeometryError(f"unsupported KML geometry {tag}")


def read_kml(data: bytes) -> tuple[list[dict], list[dict]]:
    _check_size(data)
    from defusedxml import ElementTree as SafeET  # blocks XXE / entity expansion attacks
    try:
        root = SafeET.fromstring(data)
    except Exception as exc:  # noqa: BLE001 — defusedxml raises several types
        raise ImportFileError(f"not valid KML: {exc}") from None
    ns = root.tag.split("}")[0][1:] if root.tag.startswith("{") else ""
    q = lambda n: f"{{{ns}}}{n}" if ns else n  # noqa: E731
    marks = list(root.iter(q("Placemark")))
    if len(marks) > LIMITS["max_features"]:
        raise ImportFileError(f"more than {LIMITS['max_features']} placemarks")
    recs, errs = [], []
    for i, pm in enumerate(marks, start=1):
        geom_el = next((c for c in pm if c.tag.split("}")[-1] in ("Point", "LineString", "Polygon", "MultiGeometry")), None)
        props = {}
        for d in pm.iter(q("Data")):
            props[d.get("name", "")] = (d.findtext(q("value")) or "").strip()
        desc = (pm.findtext(q("description")) or "").strip()
        if desc:
            props["description"] = desc[:4000]
        try:
            geom = _kml_geometry(geom_el, ns) if geom_el is not None else None
        except (GeometryError, ValueError, IndexError) as exc:
            errs.append({"row": i, "name": pm.findtext(q("name")), "error": f"geometry: {exc}"})
            continue
        r = _record(i, pm.findtext(q("name")), props.pop("category", None), geom, props, errs)
        if r:
            recs.append(r)
    return recs, errs


def read_kmz(data: bytes) -> tuple[list[dict], list[dict]]:
    _check_size(data)
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise ImportFileError("not a valid KMZ (zip) file") from None
    if sum(i.file_size for i in zf.infolist()) > LIMITS["max_kmz_uncompressed"]:
        raise ImportFileError("KMZ expands beyond the 20 MB limit")
    kml = next((n for n in zf.namelist() if n.lower().endswith(".kml") and "/" not in n.strip("/")), None) or \
        next((n for n in zf.namelist() if n.lower().endswith(".kml")), None)
    if not kml:
        raise ImportFileError("KMZ contains no .kml document")
    return read_kml(zf.read(kml))


# ----------------------------------------------------------------------------- GeoPackage
def _gpkg_geometry(blob: bytes):
    """Decode a GeoPackage geometry blob (OGC 12-128r18 §2.1.3): 'GP' magic, version, flags, srs_id, envelope, WKB."""
    if len(blob) < 8 or blob[:2] != b"GP":
        raise GeometryError("not a GeoPackage geometry blob")
    flags = blob[3]
    if flags & 0b0010_0000:
        raise GeometryError("extended GeoPackage geometry types are not supported")
    empty = bool(flags & 0b0001_0000)
    env = (flags >> 1) & 0b111
    env_len = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}.get(env)
    if env_len is None:
        raise GeometryError("invalid GeoPackage envelope indicator")
    srs_id = struct.unpack("<i" if flags & 1 else ">i", blob[4:8])[0]
    if empty:
        return None, srs_id
    return shp_wkb.loads(bytes(blob[8 + env_len:])), srs_id


def read_gpkg(data: bytes, layer: str | None = None) -> tuple[list[dict], list[dict]]:
    _check_size(data)
    if not data.startswith(b"SQLite format 3\x00"):
        raise ImportFileError("not a GeoPackage (SQLite) file")
    fd, path = tempfile.mkstemp(suffix=".gpkg")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        try:
            layers = [r[0] for r in con.execute("select table_name from gpkg_contents where data_type = 'features'")]
            if not layers:
                raise ImportFileError("GeoPackage has no feature layers")
            name = layer or layers[0]
            if name not in layers:
                raise ImportFileError(f"layer {name!r} not found; available: {layers}")
            gcol, srs = con.execute("select column_name, srs_id from gpkg_geometry_columns where table_name = ?", (name,)).fetchone()
            org = con.execute("select organization, organization_coordsys_id from gpkg_spatial_ref_sys where srs_id = ?", (srs,)).fetchone()
            if not org or org[0] is None or org[1] in (None, 0, -1):
                raise ImportFileError("layer CRS is undefined in the GeoPackage; cannot place features")
            crs = f"{org[0].upper()}:{org[1]}"
            qname = '"' + name.replace('"', '""') + '"'   # identifier from an untrusted file: always quote + escape
            cols = [r[1] for r in con.execute(f"pragma table_info({qname})")]
            n = con.execute(f"select count(*) from {qname}").fetchone()[0]  # noqa: S608 — identifier quoted+escaped; values are never interpolated
            if n > LIMITS["max_features"]:
                raise ImportFileError(f"layer has {n} features; limit {LIMITS['max_features']}")
            recs, errs = [], []
            for i, row in enumerate(con.execute(f"select * from {qname}"), start=1):  # noqa: S608 — escaped identifier
                rec = dict(zip(cols, row, strict=True))
                blob = rec.pop(gcol)
                try:
                    g, _ = _gpkg_geometry(blob) if blob else (None, None)
                    if g is not None and crs != "EPSG:4326":
                        g = transform_geometry(g, crs, "EPSG:4326")
                except (GeometryError, ValueError, struct.error) as exc:
                    errs.append({"row": i, "name": rec.get("name"), "error": f"geometry: {exc}"})
                    continue
                props = {k: v for k, v in rec.items() if k not in ("name", "category", "fid") and isinstance(v, (str, int, float)) and v is not None}
                r = _record(i, rec.get("name"), rec.get("category"), g, props, errs)
                if r:
                    recs.append(r)
            return recs, errs
        finally:
            con.close()
    except sqlite3.DatabaseError as exc:
        raise ImportFileError(f"could not read GeoPackage: {exc}") from None
    finally:
        os.unlink(path)


def read_any(filename: str, data: bytes) -> tuple[str, list[dict], list[dict]]:
    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    ext = {"json": "geojson"}.get(ext, ext)
    readers = {"csv": read_csv, "geojson": read_geojson, "kml": read_kml, "kmz": read_kmz, "gpkg": read_gpkg}
    if ext not in readers:
        raise ImportFileError(f"unsupported file type .{ext}; supported: CSV, GeoJSON, KML, KMZ, GeoPackage")
    recs, errs = readers[ext](data)
    return ext, recs, errs
