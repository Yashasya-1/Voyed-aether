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
    item("overview", "active-alerts", "Active Alerts", "Siren", ALL, "partial", 1,
      "Alerts raised for your organisation's infrastructure. Automated alert generation arrives with the risk engine (Phase 6)."),
  ]},
  { id: "earth", label: "Earth Intelligence", items: [
    item("earth", "atmospheric-analysis", "Atmospheric Analysis", "CloudSun", ALL, "partial", 2, "Point conditions and forecasts from NWP models (GFS, ECMWF IFS, best-match) via Open-Meteo, labelled as model output. Gridded regional analysis planned.", ["open-meteo", "nasa-power"]),
    item("earth", "satellite-observations", "Satellite Observations", "Satellite", ALL, "partial", 2, "Sentinel-2 L2A scene search and cloud-masked NDVI/NDWI processing. MODIS/VIIRS and geostationary imagery not yet integrated.", ["earth-search-s2"]),
    item("earth", "weather-forecasting", "Weather Forecasting", "CloudRain", ALL, "partial", 2, "Point forecasts from established NWP models (GFS, ECMWF IFS). Voyed does not produce its own forecasts.", ["open-meteo"], "/earth/atmospheric-analysis"),
    item("earth", "flood-intelligence", "Flood Intelligence", "Waves", ALL, "planned", 4, "SAR change-detection flood extent and precipitation accumulation.", ["esa-sentinel-1", "nasa-gpm-imerg"]),
    item("earth", "wildfire-intelligence", "Wildfire Intelligence", "Flame", ALL, "partial", 2, "NASA FIRMS active-fire detections (requires a server-side MAP_KEY). Asset proximity planned.", ["nasa-firms"]),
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
    item("infrastructure", "asset-registry", "Asset Registry", "Building2", ALL, "partial", 3, "Register and browse your organisation's infrastructure (tenant-isolated)."),
    item("infrastructure", "terrestrial-infrastructure", "Terrestrial Infrastructure", "Factory", ALL, "planned", 3, "Engineering profiles, thresholds and vulnerability parameters for ground assets."),
    item("infrastructure", "orbital-infrastructure", "Orbital Infrastructure", "SatelliteDish", ALL, "planned", 3, "Satellite profiles: NORAD ID, mass, area, drag coefficient, element sets."),
    item("infrastructure", "risk-assessments", "Risk Assessments", "Gauge", ALL, "planned", 6, "Hazard × exposure × vulnerability assessments with explicit abstention."),
    item("infrastructure", "scenario-analysis", "Scenario Analysis", "GitBranch", ANALYSTS, "planned", 6, "What-if analysis with clearly labelled simulated inputs."),
  ]},
  { id: "research", label: "Research", items: [
    item("research", "scientific-workspace", "Scientific Workspace", "FlaskConical", ANALYSTS, "partial", 2, "Submit bounded analyses (ENV-001 point anomalies, SW-001 historical storms, Sentinel-2 indices), monitor, inspect, download and save."),
    item("research", "dataset-explorer", "Dataset Explorer", "Database", ANALYSTS, "planned", 2, "Browse ingested datasets with provenance."),
    item("research", "model-performance", "Model Performance", "LineChart", ANALYSTS, "planned", 7, "Validation metrics (MAE, RMSE, Brier, F1, IoU) against baselines."),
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
