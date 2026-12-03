// No imports: also loaded by next.config.ts.
/** Old routes (≤ v0.4.5) → new routes. Applied as permanent redirects in next.config.ts so saved links keep working. */
export const ROUTE_REDIRECTS: { source: string; destination: string }[] = [
  { source: "/dashboard", destination: "/overview" },
  { source: "/overview/active-alerts", destination: "/alerts" },
  { source: "/infrastructure/alerts", destination: "/alerts" },
  { source: "/infrastructure/asset-registry", destination: "/infrastructure/terrestrial" },
  { source: "/research/analysis-history", destination: "/analysis/history" },
  { source: "/research/scientific-workspace", destination: "/analysis/advanced" },
  { source: "/research/dataset-explorer", destination: "/research/datasets" },
  { source: "/research/scientific-reports", destination: "/reports" },
  { source: "/earth/forecast-workspace", destination: "/analysis/forecast" },
  { source: "/earth/weather-forecasting", destination: "/earth/atmospheric-analysis" },
  { source: "/space/geomagnetic-activity", destination: "/space/space-weather" },
  { source: "/administration/settings", destination: "/settings" },
  { source: "/administration/user-management", destination: "/settings/team" },
  { source: "/administration/organisation-management", destination: "/settings/organisation" },
  { source: "/administration/data-sources", destination: "/settings/integrations" },
  { source: "/administration/system-health", destination: "/settings/system" },
];
