"""Infrastructure classification system (Phase 3).

Single source of truth for infrastructure types, their engineering specification schemas and the environmental
exposure variables relevant to them. The database seed (`database/seeds/0003_phase3_infrastructure_catalogue.sql`)
is generated from this module by `scripts/generate_infrastructure_seed.py`, and a test checks they agree.

Design notes
* Category groups A–E follow the Phase 3 brief. Each type declares the geometry kinds that make sense for it.
* Specification schemas are *declarations of what may be recorded*, never defaults: an asset only has a value for a
  parameter when someone supplied it, with provenance (see PROVENANCE). Nothing here is a typical or assumed value.
* Different types deliberately use different parameter sets; there is no universal vulnerability model.
* `functional=True` marks the Phase 3 subset with type-specific schemas and threshold templates exercised by tests and
  demonstrations. Other types use the shared terrestrial / spacecraft schema only ("generic schema").
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

ParamKind = Literal["number", "integer", "text", "enum", "date", "json", "boolean"]
Section = Literal["general", "geographic", "engineering", "operational", "spacecraft"]

PROVENANCE = {
    "user_provided": "Entered by an organisation user without a cited document",
    "manufacturer_specification": "From a manufacturer datasheet or specification (cite it)",
    "public_source": "From a published public source (cite it)",
    "model_estimate": "Estimated by a model or derived calculation (name the method)",
    "engineering_assumption": "Explicit engineering assumption (state the reasoning); not a measured value",
    "unknown": "Value not known — recorded so the gap is visible",
}

GROUPS = {
    "A": ("civil", "Civil infrastructure"),
    "B": ("energy", "Energy infrastructure"),
    "C": ("digital", "Digital infrastructure"),
    "D": ("agricultural", "Agricultural infrastructure"),
    "E": ("space", "Space infrastructure"),
}


@dataclass(frozen=True)
class ParamDef:
    key: str
    label: str
    section: Section
    kind: ParamKind = "number"
    unit: str | None = None
    minimum: float | None = None
    maximum: float | None = None
    options: tuple[str, ...] = ()
    help: str = ""


@dataclass(frozen=True)
class InfraType:
    code: str
    label: str
    group: str                        # A–E
    domain: Literal["terrestrial", "orbital"]
    geometry_kinds: tuple[str, ...]   # point, line, polygon, multipolygon, bbox, orbit
    exposure_variables: tuple[str, ...]
    specific_params: tuple[ParamDef, ...] = ()
    functional: bool = False
    legacy_codes: tuple[str, ...] = field(default=())   # Phase 1 codes mapped onto this type

    def schema(self) -> list[ParamDef]:
        base = SPACECRAFT_PARAMS if self.domain == "orbital" else TERRESTRIAL_PARAMS
        keys = {p.key for p in self.specific_params}
        return [p for p in base if p.key not in keys] + list(self.specific_params)


def P(key, label, section, kind="number", unit=None, minimum=None, maximum=None, options=(), help=""):  # noqa: A002
    return ParamDef(key, label, section, kind, unit, minimum, maximum, tuple(options), help)


# ----------------------------------------------------------------------------- shared schemas
TERRESTRIAL_PARAMS: tuple[ParamDef, ...] = (
    # geographic
    P("surrounding_terrain", "Surrounding terrain", "geographic", "text"),
    P("nearest_water_body", "Nearest water body", "geographic", "text"),
    P("distance_to_water_body_km", "Distance to nearest water body", "geographic", unit="km", minimum=0),
    P("distance_to_coast_km", "Distance from coastline", "geographic", unit="km", minimum=0),
    P("land_cover", "Land cover", "geographic", "text"),
    P("drainage_characteristics", "Drainage characteristics", "geographic", "text"),
    # engineering
    P("length_m", "Length", "engineering", unit="m", minimum=0),
    P("width_m", "Width", "engineering", unit="m", minimum=0),
    P("height_m", "Height", "engineering", unit="m", minimum=0),
    P("footprint_area_m2", "Footprint area", "engineering", unit="m²", minimum=0),
    P("construction_materials", "Construction materials", "engineering", "text"),
    P("structural_configuration", "Structural configuration", "engineering", "text"),
    P("foundation_characteristics", "Foundation characteristics", "engineering", "text"),
    P("design_standard", "Design specification / standard", "engineering", "text"),
    P("operating_temperature_min_c", "Minimum operating temperature", "engineering", unit="°C", minimum=-90, maximum=60),
    P("operating_temperature_max_c", "Maximum operating temperature", "engineering", unit="°C", minimum=-40, maximum=150),
    P("design_wind_speed_ms", "Wind tolerance (design wind speed)", "engineering", unit="m/s", minimum=0, maximum=120,
      help="State the averaging period (e.g. 3-s gust, 10-min mean) in the source reference."),
    P("flood_tolerance_m", "Flood tolerance (water depth)", "engineering", unit="m", minimum=0),
    P("ingress_protection", "Water ingress protection (IP code)", "engineering", "text"),
    P("equipment_specifications", "Equipment specifications", "engineering", "text"),
    # operational
    P("operating_schedule", "Operating schedule", "operational", "text"),
    P("max_permissible_conditions", "Maximum permissible environmental conditions", "operational", "text"),
    P("shutdown_thresholds", "Shutdown thresholds (narrative)", "operational", "text",
      help="Numeric limits belong in Operational thresholds, where they are evaluated."),
    P("maintenance_requirements", "Maintenance requirements", "operational", "text"),
    P("historical_disruptions", "Historical disruptions", "operational", "text"),
    P("historical_environmental_incidents", "Historical environmental incidents", "operational", "text"),
    P("emergency_procedures", "Emergency response procedures", "operational", "text"),
)

SPACECRAFT_PARAMS: tuple[ParamDef, ...] = (
    P("mass_kg", "Spacecraft mass", "spacecraft", unit="kg", minimum=0.01),
    P("cross_section_m2", "Cross-sectional area (drag)", "spacecraft", unit="m²", minimum=1e-4,
      help="Area normal to the relative wind; depends on attitude."),
    P("drag_coefficient", "Drag coefficient Cd", "spacecraft", minimum=0.5, maximum=5.0,
      help="Dimensionless. 2.2 is a common free-molecular assumption — record it as an engineering assumption if used."),
    P("ballistic_coefficient_kg_m2", "Ballistic coefficient m/(Cd·A)", "spacecraft", unit="kg/m²", minimum=0.01),
    P("attitude_configuration", "Attitude configuration", "spacecraft", "text"),
    P("solar_panel_area_m2", "Solar panel area", "spacecraft", unit="m²", minimum=0),
    P("radiation_shielding_mm_al", "Radiation shielding (Al-equivalent)", "spacecraft", unit="mm", minimum=0),
    P("component_tid_tolerance_krad", "Electronic component TID tolerance", "spacecraft", unit="krad(Si)", minimum=0),
    P("communication_frequencies", "Communication frequencies", "spacecraft", "text"),
    P("propulsion", "Propulsion capability", "spacecraft", "text"),
    P("operational_constraints", "Operational constraints", "spacecraft", "text"),
)

ATMOS_BASIC = ("air_temperature_2m", "precipitation", "wind_speed_10m", "wind_gusts_10m", "relative_humidity_2m",
               "pressure_msl", "fire_proximity")
SPACE_ENV = ("kp_index", "dst_index", "proton_flux_ge10mev", "xray_flux_long", "solar_wind_speed", "imf_bz_gsm")


def T(code, label, group, domain, geoms, exposure, params=(), functional=False, legacy=()):
    return InfraType(code, label, group, domain, tuple(geoms), tuple(exposure), tuple(params), functional, tuple(legacy))


PT, LN, PG, MP, BB, ORB = "point", "line", "polygon", "multipolygon", "bbox", "orbit"
AREA = (PT, PG, MP, BB)
LINEAR = (PT, LN)

TYPES: tuple[InfraType, ...] = (
    # ---------------- A civil
    T("residential_building", "Residential building", "A", "terrestrial", AREA, ATMOS_BASIC, legacy=("building",)),
    T("commercial_building", "Commercial building", "A", "terrestrial", AREA, ATMOS_BASIC),
    T("industrial_building", "Industrial building", "A", "terrestrial", AREA, ATMOS_BASIC, legacy=("industrial_facility",)),
    T("bridge", "Bridge", "A", "terrestrial", (PT, LN, PG), ATMOS_BASIC + ("soil_moisture_surface",), (
        P("main_span_m", "Main span", "engineering", unit="m", minimum=0),
        P("deck_material", "Deck material", "engineering", "text"),
        P("vertical_clearance_m", "Vertical clearance above water/ground", "engineering", unit="m", minimum=0),
        P("crossing_water_body", "Water body crossed", "geographic", "text"),
    ), functional=True, legacy=("bridge",)),
    T("highway", "Highway", "A", "terrestrial", LINEAR, ATMOS_BASIC + ("soil_moisture_surface",), (
        P("length_km", "Length", "engineering", unit="km", minimum=0),
        P("lanes", "Number of lanes", "engineering", "integer", minimum=1, maximum=20),
        P("surface_type", "Surface type", "engineering", "text"),
    ), functional=True, legacy=("highway",)),
    T("tunnel", "Tunnel", "A", "terrestrial", LINEAR, ATMOS_BASIC),
    T("railway", "Railway", "A", "terrestrial", LINEAR, ATMOS_BASIC + ("soil_moisture_surface",), (
        P("length_km", "Length", "engineering", unit="km", minimum=0),
        P("track_gauge_mm", "Track gauge", "engineering", unit="mm", minimum=500, maximum=2000),
        P("electrification", "Electrification", "engineering", "text"),
        P("rail_temperature_limit_c", "Rail temperature limit (operator)", "operational", unit="°C", minimum=0, maximum=100),
    ), functional=True, legacy=("railway",)),
    T("railway_station", "Railway station", "A", "terrestrial", AREA, ATMOS_BASIC),
    T("airport", "Airport", "A", "terrestrial", AREA, ATMOS_BASIC + ("wind_direction_10m", "visibility"), (
        P("icao_code", "ICAO code", "general", "text"),
        P("iata_code", "IATA code", "general", "text"),
        P("runways", "Runways (designator, true heading °, length m)", "engineering", "json",
          help='List of {"designator": "09/27", "true_heading_deg": 92.0, "length_m": 2800}. '
               "Use TRUE headings (magnetic headings differ by the local declination)."),
        P("aerodrome_elevation_m", "Aerodrome elevation", "geographic", unit="m"),
    ), functional=True, legacy=("airport",)),
    T("port", "Port", "A", "terrestrial", AREA, ATMOS_BASIC, legacy=("port",)),
    T("dam", "Dam", "A", "terrestrial", (PT, LN, PG), ATMOS_BASIC + ("soil_moisture_surface",), (
        P("dam_height_m", "Dam height", "engineering", unit="m", minimum=0),
        P("reservoir_capacity_mcm", "Reservoir capacity", "engineering", unit="million m³", minimum=0),
        P("spillway_capacity_m3s", "Spillway capacity", "engineering", unit="m³/s", minimum=0),
    ), legacy=("dam",)),
    T("reservoir", "Reservoir", "A", "terrestrial", AREA, ATMOS_BASIC),
    # ---------------- B energy
    T("solar_farm", "Solar farm", "B", "terrestrial", AREA,
      ("air_temperature_2m", "surface_temperature", "shortwave_radiation", "wind_speed_10m", "wind_gusts_10m",
       "precipitation", "cloud_cover", "relative_humidity_2m", "fire_proximity"), (
        P("capacity_mw_dc", "Installed capacity (DC)", "engineering", unit="MW", minimum=0),
        P("capacity_mw_ac", "Export capacity (AC)", "engineering", unit="MW", minimum=0),
        P("module_type", "Module technology", "engineering", "text"),
        P("module_temp_coefficient_pct_per_c", "Module power temperature coefficient", "engineering", unit="%/°C",
          minimum=-1.0, maximum=0.0),
        P("mounting", "Mounting", "engineering", "enum", options=("fixed_tilt", "single_axis_tracker", "dual_axis_tracker", "unknown")),
        P("tilt_deg", "Tilt", "engineering", unit="°", minimum=0, maximum=90),
        P("azimuth_deg", "Azimuth (true)", "engineering", unit="°", minimum=0, maximum=360),
        P("tracker_stow_wind_ms", "Tracker stow wind speed", "operational", unit="m/s", minimum=0, maximum=60),
    ), functional=True, legacy=("solar_farm",)),
    T("wind_farm", "Wind farm", "B", "terrestrial", AREA,
      ("wind_speed_10m", "wind_gusts_10m", "air_temperature_2m", "precipitation", "fire_proximity"), (
        P("turbine_count", "Number of turbines", "engineering", "integer", minimum=1),
        P("hub_height_m", "Hub height", "engineering", unit="m", minimum=10, maximum=250),
        P("rotor_diameter_m", "Rotor diameter", "engineering", unit="m", minimum=5, maximum=300),
        P("cut_in_speed_ms", "Cut-in wind speed (hub height)", "operational", unit="m/s", minimum=0, maximum=10),
        P("rated_speed_ms", "Rated wind speed (hub height)", "operational", unit="m/s", minimum=5, maximum=25),
        P("cut_out_speed_ms", "Cut-out wind speed (hub height)", "operational", unit="m/s", minimum=10, maximum=40),
        P("iec_wind_class", "IEC 61400-1 wind class", "engineering", "text"),
    ), functional=True, legacy=("wind_farm",)),
    T("thermal_power_station", "Thermal power station", "B", "terrestrial", AREA, ATMOS_BASIC, legacy=("power_station",)),
    T("hydroelectric_station", "Hydroelectric power station", "B", "terrestrial", AREA, ATMOS_BASIC),
    T("electrical_substation", "Electrical substation", "B", "terrestrial", AREA, ATMOS_BASIC + ("kp_index",), (
        P("voltage_kv", "Highest voltage", "engineering", unit="kV", minimum=0),
        P("transformer_count", "Transformers", "engineering", "integer", minimum=0),
    ), functional=True),
    T("transmission_line", "Transmission line", "B", "terrestrial", LINEAR, ATMOS_BASIC + ("kp_index",), (
        P("voltage_kv", "Voltage", "engineering", unit="kV", minimum=0),
        P("length_km", "Length", "engineering", unit="km", minimum=0),
        P("conductor_type", "Conductor type", "engineering", "text"),
        P("conductor_max_temp_c", "Conductor maximum operating temperature", "operational", unit="°C", minimum=0, maximum=250),
    ), functional=True, legacy=("transmission_network",)),
    T("battery_storage", "Battery storage facility", "B", "terrestrial", AREA, ATMOS_BASIC),
    T("oil_gas_facility", "Oil and gas facility", "B", "terrestrial", AREA, ATMOS_BASIC),
    # ---------------- C digital
    T("data_centre", "Data centre", "C", "terrestrial", AREA,
      ("air_temperature_2m", "relative_humidity_2m", "precipitation", "wind_gusts_10m", "fire_proximity"), (
        P("it_load_mw", "IT load", "engineering", unit="MW", minimum=0),
        P("cooling_type", "Cooling type", "engineering", "text"),
        P("cooling_design_ambient_c", "Cooling design ambient temperature", "operational", unit="°C", minimum=0, maximum=60),
        P("tier", "Uptime tier (as certified)", "engineering", "text"),
    ), functional=True),
    T("telecom_tower", "Telecommunications tower", "C", "terrestrial", (PT,), ATMOS_BASIC, legacy=("telecommunications",)),
    T("ground_station", "Ground communication station", "C", "terrestrial", AREA, ATMOS_BASIC + ("kp_index", "xray_flux_long")),
    T("fibre_route", "Fibre-optic infrastructure", "C", "terrestrial", LINEAR, ATMOS_BASIC),
    T("satcom_terminal", "Satellite communication terminal", "C", "terrestrial", (PT,), ATMOS_BASIC + ("xray_flux_long",)),
    # ---------------- D agricultural
    T("agricultural_land", "Agricultural land", "D", "terrestrial", (PG, MP, BB), ATMOS_BASIC + ("soil_moisture_surface", "shortwave_radiation")),
    T("irrigation_system", "Irrigation system", "D", "terrestrial", (PT, LN, PG), ATMOS_BASIC + ("soil_moisture_surface",)),
    T("greenhouse", "Greenhouse", "D", "terrestrial", AREA, ATMOS_BASIC + ("shortwave_radiation",)),
    T("water_storage", "Water storage facility", "D", "terrestrial", AREA, ATMOS_BASIC),
    T("agri_processing", "Agricultural processing facility", "D", "terrestrial", AREA, ATMOS_BASIC),
    # ---------------- E space
    T("leo_satellite", "Low Earth orbit satellite", "E", "orbital", (ORB,), SPACE_ENV + ("thermospheric_density",), functional=True, legacy=("satellite",)),
    T("meo_satellite", "Medium Earth orbit satellite", "E", "orbital", (ORB,), SPACE_ENV, functional=True),
    T("geo_satellite", "Geostationary satellite", "E", "orbital", (ORB,), SPACE_ENV, functional=True),
    T("heo_satellite", "Highly elliptical orbit satellite", "E", "orbital", (ORB,), SPACE_ENV + ("thermospheric_density",), functional=True),
    T("satellite_constellation", "Satellite constellation", "E", "orbital", (ORB,), SPACE_ENV),
    T("space_station", "Space station", "E", "orbital", (ORB,), SPACE_ENV + ("thermospheric_density",), functional=True, legacy=("space_station",)),
    T("space_telescope", "Space telescope", "E", "orbital", (ORB,), SPACE_ENV),
    T("scientific_spacecraft", "Scientific spacecraft", "E", "orbital", (ORB,), SPACE_ENV),
    T("launch_facility", "Launch facility", "E", "terrestrial", AREA, ATMOS_BASIC + ("visibility", "wind_direction_10m"), legacy=("launch_facility",)),
)

BY_CODE: dict[str, InfraType] = {t.code: t for t in TYPES}
LEGACY_MAP: dict[str, str] = {lc: t.code for t in TYPES for lc in t.legacy_codes}


def get_type(code: str) -> InfraType:
    code = LEGACY_MAP.get(code, code) if code not in BY_CODE else code
    if code not in BY_CODE:
        raise KeyError(f"unknown infrastructure type: {code}")
    return BY_CODE[code]


class ParameterError(ValueError):
    pass


def validate_parameter(type_code: str, key: str, value: Any, unit: str | None, provenance: str, source_reference: str | None = None) -> dict:
    """Validate one engineering parameter against the type's schema. Returns the normalised record.

    Rules: provenance must be in PROVENANCE; 'unknown' requires value None; any other provenance requires a value;
    manufacturer/public sources require a reference; numeric values must be finite, use the schema unit, and fall
    inside physical bounds. The function never fills in a value."""
    t = get_type(type_code)
    pdef = next((p for p in t.schema() if p.key == key), None)
    if pdef is None:
        raise ParameterError(f"'{key}' is not a parameter of {t.label}")
    if provenance not in PROVENANCE:
        raise ParameterError(f"provenance must be one of {sorted(PROVENANCE)}")
    if provenance == "unknown":
        if value not in (None, ""):
            raise ParameterError("a parameter marked 'unknown' cannot have a value")
        return {"key": key, "value_num": None, "value_text": None, "value_json": None, "unit": pdef.unit, "provenance": "unknown",
                "source_reference": source_reference, "section": pdef.section}
    if value is None or value == "":
        raise ParameterError(f"'{pdef.label}' needs a value (or mark it unknown)")
    if provenance in ("manufacturer_specification", "public_source") and not (source_reference or "").strip():
        raise ParameterError("manufacturer and public-source values must cite a source reference")
    if provenance in ("model_estimate", "engineering_assumption") and not (source_reference or "").strip():
        raise ParameterError("model estimates and engineering assumptions must state the method or reasoning")
    rec = {"key": key, "value_num": None, "value_text": None, "value_json": None, "unit": pdef.unit, "provenance": provenance,
           "source_reference": (source_reference or None), "section": pdef.section}
    if pdef.kind in ("number", "integer"):
        if unit not in (None, "", pdef.unit):
            raise ParameterError(f"'{pdef.label}' must be given in {pdef.unit or 'dimensionless units'}, not {unit}")
        try:
            v = float(value)
        except (TypeError, ValueError):
            raise ParameterError(f"'{pdef.label}' must be a number") from None
        if v != v or v in (float("inf"), float("-inf")):
            raise ParameterError(f"'{pdef.label}' must be finite")
        if pdef.kind == "integer" and not float(v).is_integer():
            raise ParameterError(f"'{pdef.label}' must be an integer")
        if pdef.minimum is not None and v < pdef.minimum or pdef.maximum is not None and v > pdef.maximum:
            raise ParameterError(f"'{pdef.label}' must be between {pdef.minimum} and {pdef.maximum} {pdef.unit or ''}".strip())
        rec["value_num"] = v
    elif pdef.kind == "enum":
        if value not in pdef.options:
            raise ParameterError(f"'{pdef.label}' must be one of {list(pdef.options)}")
        rec["value_text"] = value
    elif pdef.kind == "json":
        if key == "runways":
            rec["value_json"] = _validate_runways(value)
        else:
            rec["value_json"] = value
    elif pdef.kind == "boolean":
        rec["value_text"] = "true" if bool(value) else "false"
    else:
        s = str(value).strip()
        if len(s) > 4000:
            raise ParameterError(f"'{pdef.label}' is limited to 4000 characters")
        rec["value_text"] = s
    return rec


def _validate_runways(value: Any) -> list[dict]:
    if not isinstance(value, list) or not 1 <= len(value) <= 12:
        raise ParameterError("runways must be a list of 1–12 runway objects")
    out = []
    for r in value:
        try:
            hd = float(r["true_heading_deg"])
        except (KeyError, TypeError, ValueError):
            raise ParameterError("each runway needs a numeric true_heading_deg") from None
        if not 0 <= hd < 360:
            raise ParameterError("true_heading_deg must be in [0, 360)")
        length = r.get("length_m")
        if length is not None and (not isinstance(length, (int, float)) or length <= 0):
            raise ParameterError("length_m must be a positive number")
        out.append({"designator": str(r.get("designator", ""))[:10], "true_heading_deg": hd, "length_m": length})
    return out


def catalogue() -> list[dict]:
    """JSON-serialisable catalogue for the API and the DB seed generator."""
    out = []
    for t in TYPES:
        d = {k: v for k, v in asdict(t).items() if k != "specific_params"}
        d["group_code"], d["group_label"] = t.group, GROUPS[t.group][1]
        d["schema"] = [asdict(p) for p in t.schema()]
        d["schema_kind"] = "type_specific" if t.specific_params else "generic"
        out.append(d)
    return out
