import type { EffectiveRole } from "./roles";

export type ModuleStatus = "operational" | "partial" | "planned";

export interface NavItem {
  slug: string;
  label: string;
  href: string;
  icon: string; // lucide icon name, resolved in the sidebar
  roles: EffectiveRole[];
  status: ModuleStatus;
  phase: number;
  summary: string;
  dataSources?: string[];
}

export interface NavSection {
  id: string;
  label: string;
  items: NavItem[];
}

const ALL: EffectiveRole[] = ["super_admin", "org_admin", "analyst", "viewer"];
const ANALYSTS: EffectiveRole[] = ["super_admin", "org_admin", "analyst"];
const ADMINS: EffectiveRole[] = ["super_admin", "org_admin"];
const SUPER: EffectiveRole[] = ["super_admin"];

const item = (section: string, slug: string, label: string, icon: string, roles: EffectiveRole[], status: ModuleStatus,
  phase: number, summary: string, dataSources?: string[], href?: string): NavItem =>
  ({ slug, label, icon, roles, status, phase, summary, dataSources, href: href ?? `/${section}/${slug}` });

export const NAVIGATION: NavSection[] = [
  { id: "overview", label: "Overview", items: [
    item("overview", "mission-control", "Mission Control", "Radar", ALL, "partial", 1,
      "Operational picture: 3D globe, propagated satellite positions, geomagnetic activity, registered infrastructure and platform status.", undefined, "/dashboard"),
    item("overview", "global-intelligence", "Global Intelligence", "Globe2", ALL, "planned", 4,
      "Cross-domain summary of active environmental and space-weather hazards worldwide."),
    item("overview", "active-alerts", "Active Alerts", "Siren", ALL, "partial", 3,
      "Open alerts for your organisation's infrastructure, including AETHER-THR-001 threshold alerts from monitoring executions."),
  ]},
  { id: "earth", label: "Earth Intelligence", items: [
    item("earth", "earth-ai", "Earth AI Overview", "BrainCircuit", ALL, "partial", 4, "Status and evidence for every Phase 4 Earth AI engine, and recent hazard results for your organisation."),
    item("earth", "atmospheric-analysis", "Atmospheric Analysis", "CloudSun", ALL, "partial", 2, "Point conditions and forecasts from NWP models (GFS, ECMWF IFS, best-match) via Open-Meteo, labelled as model output. Gridded regional analysis planned.", ["open-meteo", "nasa-power"]),
    item("earth", "satellite-observations", "Satellite Observations", "Satellite", ALL, "partial", 2, "Sentinel-2 L2A scene search and cloud-masked NDVI/NDWI processing. MODIS/VIIRS and geostationary imagery not yet integrated.", ["earth-search-s2"]),
    item("earth", "weather-forecasting", "Weather Forecasting", "CloudRain", ALL, "partial", 2, "Point forecasts from established NWP models (GFS, ECMWF IFS). Voyed does not produce its own forecasts.", ["open-meteo"], "/earth/atmospheric-analysis"),
    item("earth", "flood-intelligence", "Flood Intelligence", "Waves", ALL, "partial", 4, "AETHER-FLD-001 Sentinel-1 flood/surface-water detection (real-data evaluation: 1 Sen1Floods11 chip), FLD-002 static HAND susceptibility screening and GloFAS discharge context. Exposure of registered assets.", ["planetary-computer", "glofas-open-meteo"]),
    item("earth", "extreme-weather", "Extreme Weather Intelligence", "CloudLightning", ALL, "partial", 4, "AETHER-ATM-001 convective, rainfall and pressure indicators from NWP and forecast threshold exposure for assets. Post-processing pending real-data validation.", ["open-meteo"]),
    item("earth", "heatwave-intelligence", "Heatwave Intelligence", "Thermometer", ALL, "partial", 4, "AETHER-HTW-001 IMD heat-wave criteria, percentile events, heat index and wet-bulb at a location; forecast exceedance.", ["nasa-power", "open-meteo"]),
    item("earth", "cyclone-intelligence", "Cyclone Intelligence", "Tornado", ALL, "partial", 4, "AETHER-CYC-001 IBTrACS historical tracks, playback and asset proximity. No Voyed cyclone forecasts; official warnings prevail.", ["ibtracs"]),
    item("earth", "drought-intelligence", "Drought Intelligence", "Sprout", ALL, "partial", 4, "AETHER-DRT-001 SPI and SPEI with a 30-year reference period (abstains otherwise).", ["nasa-power"]),
    item("earth", "change-detection", "Environmental Change Detection", "ScanSearch", ALL, "partial", 4, "AETHER-CHG-001 Sentinel-2 NDVI change with seasonal guard (experimental). Change is not damage.", ["earth-search-s2"]),
    item("earth", "forecast-workspace", "Forecast Workspace", "Workflow", ALL, "partial", 4, "Select region or asset, hazard, datasets, model and horizon; run, monitor, inspect, review exposure, save and export.", ["planetary-computer", "open-meteo", "nasa-power", "ibtracs"]),
    item("earth", "historical-events", "Historical Event Explorer", "History", ALL, "partial", 4, "Documented case studies (Kerala 2018, Spain 2019, Assam 2022, Amphan, Biparjoy…) and stored hazard results."),
    item("earth", "wildfire-intelligence", "Wildfire Intelligence", "Flame", ALL, "partial", 4, "NASA FIRMS detections (server MAP_KEY), AETHER-FIR-001 clustering, event tracking, asset proximity and Canadian FWI. Thermal detections are not confirmed wildfires.", ["nasa-firms", "open-meteo"]),
    item("earth", "environmental-anomalies", "Environmental Anomalies", "Activity", ALL, "partial", 2, "AETHER-ENV-001 seasonal anomaly and threshold detection — run from the Scientific Workspace (analysts).", ["nasa-power"]),
    item("earth", "land-surface-analysis", "Land Surface Analysis", "Mountain", ALL, "planned", 4, "Land-surface temperature, vegetation and soil moisture."),
  ]},
  { id: "space", label: "Space Intelligence", items: [
    item("space", "solar-observatory", "Solar Observatory", "Sun", ALL, "partial", 2, "Latest SDO AIA/HMI imagery, GOES X-ray flux, official flare list, solar wind and alerts.", ["nasa-sdo", "noaa-swpc"]),
    item("space", "space-weather", "Space Weather", "Zap", ALL, "partial", 2, "Kp, solar wind, IMF Bz, X-ray, protons, official NOAA G/S/R scales and alerts, with the AETHER-SW-001 assessment. Pending live validation.", ["noaa-swpc", "gfz-kp", "wdc-kyoto-dst"]),
    item("space", "geomagnetic-activity", "Geomagnetic Activity", "Magnet", ALL, "partial", 2, "Real-time Kp, definitive GFZ Kp and Kyoto Dst; historical storm analysis in the Scientific Workspace.", ["noaa-swpc", "gfz-kp", "wdc-kyoto-dst"], "/space/space-weather"),
    item("space", "orbital-monitoring", "Orbital Monitoring", "Orbit", ALL, "partial", 2, "Catalogue search, orbital parameters and SGP4-propagated positions from CelesTrak element sets (estimates, not tracking measurements).", ["celestrak-gp"]),
    item("space", "satellite-risk-assessment", "Satellite Risk Assessment", "ShieldAlert", ALL, "planned", 6, "Space-weather exposure of registered spacecraft. No failure probabilities without validated vulnerability models."),
  ]},
  { id: "infrastructure", label: "Infrastructure", items: [
    item("infrastructure", "overview", "Infrastructure Overview", "LayoutGrid", ALL, "partial", 3,
      "Registered assets, monitoring status, threshold exceedances and geographic distribution for your organisation.", undefined, "/infrastructure"),
    item("infrastructure", "terrestrial-infrastructure", "Terrestrial Infrastructure", "Factory", ALL, "partial", 3,
      "Asset registry: points, lines, polygons and boxes; engineering parameters with provenance; CSV/GeoJSON/KML/GeoPackage import; groups; export.",
      ["open-meteo", "nasa-power", "nasa-firms"], "/infrastructure/terrestrial"),
    item("infrastructure", "orbital-infrastructure", "Orbital Infrastructure", "SatelliteDish", ALL, "partial", 3,
      "Spacecraft profiles from the public catalogue (NORAD) or manual TLEs; SGP4 propagation, NRLMSIS density, preliminary drag foundation.",
      ["celestrak-gp", "gfz-kp"], "/infrastructure/orbital"),
    item("infrastructure", "register", "Register Asset", "PlusSquare", ANALYSTS, "partial", 3, "Guided 7-step registration that allows incomplete engineering profiles without inventing values.", undefined, "/infrastructure/new"),
    item("infrastructure", "groups", "Asset Groups", "FolderTree", ALL, "partial", 3, "Organise assets into groups for filtering and monitoring.", undefined, "/infrastructure/groups"),
    item("infrastructure", "monitoring", "Monitoring", "Activity", ALL, "partial", 3,
      "Monitoring configurations and execution history. On-demand; scheduled runs only with an external scheduler (no 24/7 claim).", undefined, "/infrastructure/monitoring"),
    item("infrastructure", "alerts", "Infrastructure Alerts", "BellRing", ALL, "partial", 3, "Deduplicated threshold alerts with acknowledgement and cooldown.", undefined, "/infrastructure/alerts"),
    item("infrastructure", "compare", "Compare Assets", "Columns3", ALL, "partial", 3, "Side-by-side exposure comparison with shared units and timestamps; no safety ranking.", undefined, "/infrastructure/compare"),
    item("infrastructure", "risk-assessments", "Risk Assessments", "Gauge", ALL, "planned", 6, "Hazard × exposure × vulnerability assessments with explicit abstention."),
    item("infrastructure", "scenario-analysis", "Scenario Analysis", "GitBranch", ANALYSTS, "planned", 6, "What-if analysis with clearly labelled simulated inputs."),
  ]},
  { id: "research", label: "Research", items: [
    item("research", "scientific-workspace", "Scientific Workspace", "FlaskConical", ANALYSTS, "partial", 2, "Submit bounded analyses (ENV-001 point anomalies, SW-001 historical storms, Sentinel-2 indices), monitor, inspect, download and save."),
    item("research", "dataset-explorer", "Dataset Explorer", "Database", ANALYSTS, "planned", 2, "Browse ingested datasets with provenance."),
    item("research", "model-registry", "Scientific Model Registry", "Boxes", ALL, "partial", 4, "Every Phase 4 model with version, status, validation scope, limitations, references and evaluations."),
    item("research", "model-performance", "Model Performance", "LineChart", ALL, "partial", 4, "Real-data evaluation metrics (IoU, F1, MAE…) and reproducible experiment runs. Synthetic tests are not shown as performance."),
    item("research", "analysis-history", "Analysis History", "History", ALL, "partial", 1, "Queued and completed analysis jobs for your organisation."),
    item("research", "scientific-reports", "Scientific Reports", "FileText", ALL, "planned", 7, "Generated PDF reports stored in your organisation workspace."),
  ]},
  { id: "administration", label: "Administration", items: [
    item("administration", "data-sources", "Data Sources", "Cable", SUPER, "partial", 2, "Live provider status (verified retrievals only), failures, latency, cache, and bounded manual refresh."),
    item("administration", "system-health", "System Health", "HeartPulse", SUPER, "partial", 1, "Backend, authentication and upstream source status."),
    item("administration", "organisation-management", "Organisation Management", "Network", SUPER, "partial", 1, "Organisations on the platform."),
    item("administration", "user-management", "User Management", "Users", ADMINS, "partial", 1, "Members and invitations. Public registration is disabled."),
    item("administration", "settings", "Settings", "Settings", ALL, "partial", 1, "Account and session settings."),
  ]},
];

export function navigationFor(role: EffectiveRole | null): NavSection[] {
  if (!role) return [];
  return NAVIGATION.map((s) => ({ ...s, items: s.items.filter((i) => i.roles.includes(role)) })).filter((s) => s.items.length > 0);
}

export function findNavItem(section: string, slug: string): NavItem | undefined {
  return NAVIGATION.find((s) => s.id === section)?.items.find((i) => i.slug === slug);
}

export function findByHref(href: string): NavItem | undefined {
  for (const s of NAVIGATION) for (const i of s.items) if (i.href === href) return i;
  return undefined;
}

export function canAccess(role: EffectiveRole | null, item: NavItem | undefined): boolean {
  return !!role && !!item && item.roles.includes(role);
}
