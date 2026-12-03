import { VoyedWordmark } from "@/components/brand";

/** Split-panel frame shared by login and password-recovery pages. */
export function AuthFrame({ title, subtitle, children }: { title: string; subtitle?: string; children: React.ReactNode }) {
  return (
    <main className="grid min-h-dvh lg:grid-cols-[1fr_minmax(420px,520px)]">
      <aside className="relative hidden overflow-hidden border-r border-line bg-surface lg:block">
        <svg className="absolute inset-0 h-full w-full opacity-[0.35]" aria-hidden="true">
          <defs>
            <pattern id="grid" width="48" height="48" patternUnits="userSpaceOnUse">
              <path d="M48 0H0V48" fill="none" stroke="var(--color-line)" strokeWidth="1" />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#grid)" />
          <g fill="none" stroke="var(--color-line-strong)" strokeWidth="1">
            <circle cx="50%" cy="55%" r="190" />
            <ellipse cx="50%" cy="55%" rx="300" ry="96" stroke="var(--color-cyan)" strokeOpacity="0.35" transform="rotate(-18)" style={{ transformOrigin: "50% 55%" }} />
            <ellipse cx="50%" cy="55%" rx="190" ry="60" />
          </g>
        </svg>
        <div className="relative flex h-full flex-col justify-between p-10">
          <VoyedWordmark />
          <div className="max-w-md">
            <p className="label-caps">Earth &amp; space infrastructure intelligence</p>
            <p className="mt-3 text-2xl font-light leading-snug text-fg">
              Know which of your assets are exposed to floods, heat, fire, storms and space weather — and how sure the science is.
            </p>
            <ul className="mt-6 space-y-3 text-sm text-muted">
              <li><span className="text-fg">Earth hazards.</span> Satellite radar flood mapping, wildfire detections, heatwave and drought indices, weather-model forecasts.</li>
              <li><span className="text-fg">Space weather and orbits.</span> Official NOAA scales, geomagnetic indices and public satellite element sets.</li>
              <li><span className="text-fg">Your infrastructure.</span> Register assets and thresholds; see exposure with every value labelled observed, forecast or derived.</li>
            </ul>
          </div>
          <p className="text-[11px] text-faint">Authorised users only. Activity is logged.</p>
        </div>
      </aside>
      <section className="flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-8 lg:hidden"><VoyedWordmark /><p className="mt-3 text-xs text-muted">Earth and space hazard intelligence for infrastructure, with every value labelled by source and uncertainty.</p></div>
          <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
          {subtitle && <p className="mt-1.5 text-sm text-muted">{subtitle}</p>}
          <div className="mt-8">{children}</div>
        </div>
      </section>
    </main>
  );
}

export function FormMessage({ tone, children }: { tone: "error" | "success" | "info"; children: React.ReactNode }) {
  const cls = tone === "error" ? "border-alert/40 bg-alert/10 text-alert" : tone === "success" ? "border-ok/40 bg-ok/10 text-ok" : "border-line-strong bg-panel text-muted";
  return <div role={tone === "error" ? "alert" : "status"} className={`rounded-[var(--radius-sm)] border px-3 py-2 text-xs ${cls}`}>{children}</div>;
}
