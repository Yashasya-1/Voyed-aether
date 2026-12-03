"use client";
import { setPreferences, usePreferences, type Theme, type ViewMode } from "@/lib/preferences";
import { cn } from "@/lib/utils";

function Choice<T extends string>({ name, legend, value, options, onChange }: {
  name: string; legend: string; value: T; options: { value: T; label: string; hint: string }[]; onChange: (v: T) => void;
}) {
  return (
    <fieldset className="space-y-2">
      <legend className="text-sm font-medium text-fg">{legend}</legend>
      <div className="grid gap-2 sm:grid-cols-3">
        {options.map((o) => (
          <label key={o.value} className={cn("cursor-pointer rounded-[var(--radius-md)] border p-3 text-sm",
            value === o.value ? "border-accent bg-accent/10" : "border-line hover:border-line-strong")}>
            <input type="radio" className="sr-only" name={name} value={o.value} checked={value === o.value} onChange={() => onChange(o.value)} />
            <span className="block font-medium text-fg">{o.label}</span>
            <span className="mt-0.5 block text-xs text-muted">{o.hint}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

/** Display preferences are per browser. They change presentation only — never which data or results are shown. */
export function PreferencesForm() {
  const p = usePreferences();
  return (
    <div className="space-y-6">
      <Choice<Theme> name="theme" legend="Theme" value={p.theme} onChange={(theme) => setPreferences({ theme })} options={[
        { value: "dark", label: "Dark", hint: "Default. Suited to control rooms and long sessions." },
        { value: "light", label: "Light", hint: "Higher ambient light, printing and screenshots." },
        { value: "system", label: "System", hint: "Follow your operating system setting." },
      ]} />
      <Choice<ViewMode> name="view" legend="Scientific detail" value={p.view} onChange={(view) => setPreferences({ view })} options={[
        { value: "standard", label: "Standard", hint: "Conclusions, confidence and limitations first; methods one click away." },
        { value: "research", label: "Research", hint: "Methods, thresholds, evidence and provenance expanded by default." },
      ]} />
      <label className="flex items-start gap-3 text-sm">
        <input type="checkbox" className="mt-1" checked={p.reduceMotion} onChange={(e) => {
          setPreferences({ reduceMotion: e.target.checked });
          document.documentElement.dataset.reduceMotion = e.target.checked ? "true" : "false";
        }} />
        <span><span className="font-medium text-fg">Reduce motion</span><span className="block text-xs text-muted">Turns off animated transitions and globe fly-to animations. Your operating system setting is always respected as well.</span></span>
      </label>
      <p className="text-xs text-faint">Preferences are stored in this browser only. Limitations and data-class labels are always shown, whichever view you choose.</p>
    </div>
  );
}
