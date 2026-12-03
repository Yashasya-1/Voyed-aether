import type { EffectiveRole } from "./roles";

/**
 * Information architecture (Phase 4.6): nine workspaces in the primary sidebar; each workspace's pages appear as
 * contextual tabs (WorkspaceNav). Scientific engines are tabs or analysis objectives, never primary navigation.
 * Every page keeps a role list — server pages call requireModuleAccess(findByHref(...)), so this file is also the
 * route-level access table. See docs/phase4_6/INFORMATION_ARCHITECTURE.md and ROUTE_MIGRATION_MATRIX.md.
 */
export type ModuleStatus = "operational" | "partial" | "planned";

export interface NavItem {
  slug: string;
  label: string;
  href: string;
  icon: string;                 // lucide icon name, resolved in the shell
  roles: EffectiveRole[];
  status: ModuleStatus;
  phase: number;
  summary: string;              // one plain-language sentence shown under the page title
  dataSources?: string[];
  hidden?: boolean;             // reachable (bookmarks, links) but not listed as a tab — planned modules
  keywords?: string[];          // command-palette search terms (engine IDs live here, not in labels)
}

export interface NavSection {
  id: string;
  label: string;
  href: string;                 // workspace landing page
  icon: string;
  number: string;               // "01"… shown quietly in the sidebar
  summary: string;
  items: NavItem[];
}

const ALL: EffectiveRole[] = ["super_admin", "org_admin", "analyst", "viewer"];
const ANALYSTS: EffectiveRole[] = ["super_admin", "org_admin", "analyst"];
const ADMINS: EffectiveRole[] = ["super_admin", "org_admin"];
const SUPER: EffectiveRole[] = ["super_admin"];

const item = (section: string, slug: string, label: string, icon: string, roles: EffectiveRole[], status: ModuleStatus,
  phase: number, summary: string, opts: { href?: string; dataSources?: string[]; hidden?: boolean; keywords?: string[] } = {}): NavItem =>
  ({ slug, label, icon, roles, status, phase, summary, dataSources: opts.dataSources, hidden: opts.hidden, keywords: opts.keywords,
    href: opts.href ?? `/${section}/${slug}` });

export const NAVIGATION: NavSection[] = [
  { id: "overview", label: "Overview", href: "/overview", icon: "LayoutDashboard", number: "01",
    summary: "What is happening, where, which of your assets are affected, and what needs attention.", items: [
      item("overview", "overview", "Overview", "LayoutDashboard", ALL, "partial", 1,
        "Operational picture: environmental events, infrastructure needing attention, alerts and recent activity.", { href: "/overview", keywords: ["mission control", "dashboard", "home"] }),
    ] },
  { id: "earth", label: "Earth Intelligence", href: "/earth", icon: "Globe2", number: "02",
    summary: "Map, current conditions, environmental hazards, satellite observations and forecasts.", items: [
      item("earth", "map", "Map & conditions", "Map", ALL, "partial", 4, "Search a place, see conditions and hazards there, and which of your assets are nearby.",
        { href: "/earth", keywords: ["globe", "geospatial", "location", "weather now"] }),
      item("earth", "atmospheric-analysis", "Weather & forecasts", "CloudSun", ALL, "partial", 2,
        "Current conditions and forecasts from established weather models (GFS, ECMWF IFS), clearly labelled as model output.", { dataSources: ["open-meteo", "nasa-power"], keywords: ["atmosphere", "forecast", "nwp", "open-meteo"] }),
      item("earth", "flood-intelligence", "Flood", "Waves", ALL, "partial", 4,
        "Satellite radar flood mapping, flood susceptibility and river discharge context, with exposure of your assets.", { dataSources: ["planetary-computer", "glofas-open-meteo"], keywords: ["AETHER-FLD-001", "AETHER-FLD-002", "sentinel-1", "inundation"] }),
      item("earth", "extreme-weather", "Severe weather", "CloudLightning", ALL, "partial", 4,
        "Convective, heavy-rain and pressure indicators from weather models, and forecast threshold exposure for assets.", { dataSources: ["open-meteo"], keywords: ["AETHER-ATM-001", "storm", "convective"] }),
      item("earth", "wildfire-intelligence", "Wildfire", "Flame", ALL, "partial", 4,
        "Satellite thermal detections grouped into fire events, fire-weather index and proximity to assets.", { dataSources: ["nasa-firms", "open-meteo"], keywords: ["AETHER-FIR-001", "firms", "fwi", "fire"] }),
      item("earth", "heatwave-intelligence", "Heatwave", "Thermometer", ALL, "partial", 4,
        "Heatwave conditions by India Meteorological Department criteria, heat index and wet-bulb temperature.", { dataSources: ["nasa-power", "open-meteo"], keywords: ["AETHER-HTW-001", "imd", "heat"] }),
      item("earth", "cyclone-intelligence", "Cyclone", "Tornado", ALL, "partial", 4,
        "Historical cyclone tracks and their closest approach to your assets. Official warnings always prevail.", { dataSources: ["ibtracs"], keywords: ["AETHER-CYC-001", "ibtracs", "storm track"] }),
      item("earth", "drought-intelligence", "Drought", "Sprout", ALL, "partial", 4,
        "Standardised precipitation and evapotranspiration indices with a 30-year reference period.", { dataSources: ["nasa-power"], keywords: ["AETHER-DRT-001", "spi", "spei"] }),
      item("earth", "change-detection", "Environmental change", "ScanSearch", ALL, "partial", 4,
        "Vegetation change between two satellite dates, with a seasonal guard. Change is not damage.", { dataSources: ["earth-search-s2"], keywords: ["AETHER-CHG-001", "ndvi", "sentinel-2"] }),
      item("earth", "satellite-observations", "Satellite imagery", "Satellite", ALL, "partial", 2,
        "Search Sentinel-2 scenes and compute cloud-masked vegetation and water indices.", { dataSources: ["earth-search-s2"], keywords: ["sentinel-2", "ndvi", "ndwi", "imagery"] }),
      item("earth", "historical-events", "Historical events", "History", ALL, "partial", 4, "Documented past events and stored hazard results for your organisation.", { keywords: ["case study", "kerala", "assam"] }),
      item("earth", "earth-ai", "Engines & evidence", "BrainCircuit", ALL, "partial", 4,
        "Every Earth hazard engine with what it can do, how it was tested and what it cannot do.", { keywords: ["earth ai", "engines", "capability"] }),
      item("earth", "land-surface-analysis", "Land surface", "Mountain", ALL, "planned", 4, "Land-surface temperature, vegetation and soil moisture.", { hidden: true }),
      item("earth", "environmental-anomalies", "Environmental anomalies", "Activity", ALL, "partial", 2, "Seasonal anomaly detection — run from the Advanced analysis workspace.", { hidden: true, href: "/analysis/advanced" }),
    ] },
  { id: "space", label: "Space Intelligence", href: "/space", icon: "Orbit", number: "03",
    summary: "Solar activity, space weather, geomagnetic conditions and orbital monitoring.", items: [
      item("space", "summary", "Summary", "Gauge", ALL, "partial", 2, "Current solar, geomagnetic and orbital conditions in plain language, with the measurements behind them.", { href: "/space", keywords: ["space summary"] }),
      item("space", "space-weather", "Space weather", "Zap", ALL, "partial", 2,
        "Geomagnetic indices, solar wind, X-ray and proton flux, official NOAA scales and alerts.", { dataSources: ["noaa-swpc", "gfz-kp", "wdc-kyoto-dst"], keywords: ["kp", "dst", "geomagnetic", "AETHER-SW-001", "storm"] }),
      item("space", "solar-observatory", "Solar activity", "Sun", ALL, "partial", 2, "Latest solar imagery, X-ray flux, flares, solar wind and alerts.", { dataSources: ["nasa-sdo", "noaa-swpc"], keywords: ["sdo", "flare", "sun"] }),
      item("space", "orbital-monitoring", "Orbital monitoring", "Orbit", ALL, "partial", 2,
        "Search satellites, see orbital parameters and estimated positions from public element sets.", { dataSources: ["celestrak-gp"], keywords: ["satellite", "tle", "norad", "sgp4"] }),
      item("space", "satellite-risk-assessment", "Satellite exposure", "ShieldAlert", ALL, "planned", 6, "Space-weather exposure of registered spacecraft.", { hidden: true }),
    ] },
  { id: "infrastructure", label: "Infrastructure", href: "/infrastructure", icon: "Building2", number: "04",
    summary: "Your registered terrestrial and orbital assets, their exposure, thresholds and monitoring.", items: [
      item("infrastructure", "overview", "All assets", "LayoutGrid", ALL, "partial", 3, "Every registered asset with status, exposure and location.", { href: "/infrastructure", keywords: ["assets", "registry"] }),
      item("infrastructure", "terrestrial", "Terrestrial", "Factory", ALL, "partial", 3,
        "Ground assets — points, lines and areas — with engineering parameters, import and export.", { href: "/infrastructure/terrestrial", dataSources: ["open-meteo", "nasa-power", "nasa-firms"], keywords: ["roads", "plants", "import"] }),
      item("infrastructure", "orbital", "Orbital", "SatelliteDish", ALL, "partial", 3, "Registered spacecraft with orbit propagation and atmospheric density.", { href: "/infrastructure/orbital", dataSources: ["celestrak-gp", "gfz-kp"], keywords: ["spacecraft"] }),
      item("infrastructure", "groups", "Groups", "FolderTree", ALL, "partial", 3, "Organise assets into groups for filtering and monitoring.", { href: "/infrastructure/groups" }),
      item("infrastructure", "monitoring", "Monitoring", "Activity", ALL, "partial", 3,
        "Monitoring configurations and run history. Runs on demand or from an external scheduler — not continuous.", { href: "/infrastructure/monitoring" }),
      item("infrastructure", "compare", "Compare", "Columns3", ALL, "partial", 3, "Side-by-side exposure of selected assets with shared units and times.", { href: "/infrastructure/compare" }),
      item("infrastructure", "register", "Register asset", "PlusSquare", ANALYSTS, "partial", 3, "Guided registration that accepts incomplete engineering profiles without inventing values.",
        { href: "/infrastructure/new", keywords: ["new asset", "add asset"] }),
      item("infrastructure", "risk-assessments", "Risk assessments", "Gauge", ALL, "planned", 6, "Hazard × exposure × vulnerability assessments.", { hidden: true }),
    ] },
  { id: "analysis", label: "Analysis", href: "/analysis", icon: "FlaskConical", number: "05",
    summary: "Start a scientific analysis, follow its progress and review results.", items: [
      item("analysis", "overview", "Analyses", "FlaskConical", ALL, "partial", 4, "Recent and saved analyses for your organisation.", { href: "/analysis" }),
      item("analysis", "new", "New analysis", "Plus", ANALYSTS, "partial", 4, "Choose what to analyse and what you want to know; the right datasets and models are selected for you.",
        { keywords: ["run analysis", "start", "wizard"] }),
      item("analysis", "history", "History", "History", ALL, "partial", 1, "Every queued, running, completed, failed and interrupted analysis.", { keywords: ["jobs", "past analyses"] }),
      item("analysis", "forecast", "Forecast workspace", "Workflow", ALL, "partial", 4, "Choose a region or asset, hazard, model and horizon; review forecast exposure.", { keywords: ["forecast workspace"] }),
      item("analysis", "advanced", "Advanced workspace", "TerminalSquare", ANALYSTS, "partial", 2,
        "Bounded research analyses (point anomalies, historical storms, Sentinel-2 indices) with full parameters.", { keywords: ["scientific workspace", "ENV-001", "SW-001"] }),
      item("analysis", "scenario-analysis", "Scenario analysis", "GitBranch", ANALYSTS, "planned", 6, "What-if analysis with clearly labelled simulated inputs.", { hidden: true }),
    ] },
  { id: "alerts", label: "Alerts", href: "/alerts", icon: "Bell", number: "06",
    summary: "Threshold alerts for your infrastructure and recent environmental events.", items: [
      item("alerts", "active", "Active", "BellRing", ALL, "partial", 3, "Alerts that have not been acknowledged.", { href: "/alerts" }),
      item("alerts", "history", "History", "Archive", ALL, "partial", 3, "Acknowledged and past alerts."),
      item("alerts", "events", "Environmental events", "Activity", ALL, "partial", 4, "Environmental events detected or recorded for your organisation (not infrastructure failures)."),
      item("alerts", "preferences", "Notification settings", "SlidersHorizontal", ALL, "partial", 3, "How alerts are raised and delivered."),
    ] },
  { id: "reports", label: "Reports", href: "/reports", icon: "FileText", number: "07",
    summary: "Printable scientific reports and exports of completed analyses.", items: [
      item("reports", "all", "Reports", "FileText", ALL, "partial", 4, "Generate a report from any completed analysis; print or save as PDF.", { href: "/reports", keywords: ["pdf", "export"] }),
    ] },
  { id: "research", label: "Research", href: "/research", icon: "Microscope", number: "08",
    summary: "Models, validation evidence, datasets and methodology for scientific users.", items: [
      item("research", "capabilities", "Capabilities", "ListChecks", ALL, "partial", 4, "What each engine can do, how it was evaluated, and whether it runs in production.", { href: "/research", keywords: ["capability matrix", "status"] }),
      item("research", "model-registry", "Model registry", "Boxes", ALL, "partial", 4, "Every model version with status, validation scope, limitations and evaluations.", { keywords: ["models", "versions"] }),
      item("research", "model-performance", "Model performance", "LineChart", ALL, "partial", 4, "Real-data evaluation metrics. Synthetic software tests are never shown as performance.", { keywords: ["iou", "mae", "metrics"] }),
      item("research", "validation", "Validation & experiments", "FlaskRound", ALL, "partial", 4, "Experiment runs, promotion decisions and which model each engine runs.", { keywords: ["experiments", "deployments", "promotion"] }),
      item("research", "datasets", "Datasets", "Database", ALL, "partial", 4, "Training and evaluation datasets with licence, citation and provenance.", { keywords: ["dataset explorer", "sen1floods11"] }),
      item("research", "methodology", "Methodology", "BookOpen", ALL, "partial", 4, "How results are produced, what data classes mean, and how to read uncertainty.", { keywords: ["provenance", "data class", "glossary"] }),
    ] },
  { id: "settings", label: "Settings", href: "/settings", icon: "Settings", number: "09",
    summary: "Your account, display preferences, organisation, team and integrations.", items: [
      item("settings", "account", "Account", "UserRound", ALL, "partial", 1, "Your profile, password and session.", { href: "/settings" }),
      item("settings", "preferences", "Preferences", "SlidersHorizontal", ALL, "partial", 4, "Theme and the depth of scientific detail shown by default.", { keywords: ["theme", "dark", "light", "research view"] }),
      item("settings", "team", "Team", "Users", ADMINS, "partial", 1, "Members and invitations. Public registration is disabled.", { keywords: ["user management", "invite"] }),
      item("settings", "organisation", "Organisations", "Network", SUPER, "partial", 1, "Organisations on the platform."),
      item("settings", "integrations", "Data integrations", "Cable", SUPER, "partial", 2, "Live provider status (verified retrievals only), failures, latency and bounded refresh.", { keywords: ["data sources", "providers"] }),
      item("settings", "system", "System", "HeartPulse", SUPER, "partial", 1, "Backend, authentication, job worker and upstream status.", { keywords: ["system health", "diagnostics"] }),
    ] },
];

export function navigationFor(role: EffectiveRole | null): NavSection[] {
  if (!role) return [];
  return NAVIGATION.map((s) => ({ ...s, items: s.items.filter((i) => i.roles.includes(role)) })).filter((s) => s.items.length > 0);
}

export function findNavItem(section: string, slug: string): NavItem | undefined {
  return NAVIGATION.find((s) => s.id === section)?.items.find((i) => i.slug === slug);
}

/** The access rule for a route. A listed (non-hidden) page wins over a hidden alias with the same href. */
export function findByHref(href: string): NavItem | undefined {
  const all = NAVIGATION.flatMap((s) => s.items);
  return all.find((i) => i.href === href && !i.hidden) ?? all.find((i) => i.href === href);
}

/** The workspace a path belongs to (longest matching prefix). */
export function sectionForPath(pathname: string): NavSection | undefined {
  return NAVIGATION.find((s) => pathname === s.href || pathname.startsWith(s.href + "/"))
    ?? NAVIGATION.find((s) => s.items.some((i) => pathname === i.href || pathname.startsWith(i.href + "/")));
}

/** The page (tab) a path belongs to: exact match first, then the longest prefix. */
export function itemForPath(pathname: string): NavItem | undefined {
  const all = NAVIGATION.flatMap((s) => s.items);
  return all.find((i) => i.href === pathname) ?? all.filter((i) => pathname.startsWith(i.href + "/")).sort((a, b) => b.href.length - a.href.length)[0];
}

export function canAccess(role: EffectiveRole | null, item: NavItem | undefined): boolean {
  return !!role && !!item && item.roles.includes(role);
}

export { ROUTE_REDIRECTS } from "./route-redirects";
