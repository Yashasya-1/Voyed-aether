import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { DataClassBadge } from "@/components/data/indicators";
import type { DataClass } from "@/lib/types";

export const metadata: Metadata = { title: "Methodology" };

const CLASSES: [DataClass, string][] = [
  ["observed", "Measured by an instrument (a station, a satellite sensor, a spacecraft at L1). May still be provisional."],
  ["forecast", "Output of a numerical weather or space-weather model for a future time. Not an observation."],
  ["historical", "Past records, including reanalysis (a model constrained by past observations, such as MERRA-2 or ERA5)."],
  ["derived", "Computed by Voyed Aether from other data with a stated method (an index, an anomaly, a detection)."],
  ["simulated", "Produced by a what-if scenario or synthetic test. Never shown as a real-world result."],
];
const TERMS: [string, string][] = [
  ["Detection", "A condition that met an engine's stated criteria. It requires further investigation; it is not a confirmed event or impact."],
  ["Susceptibility", "How prone a place is to a hazard from static factors (terrain, drainage). It is not the probability that the hazard will occur."],
  ["Exposure", "Whether an asset lies where a hazard condition is present or forecast. Exposure is not damage."],
  ["Baseline method", "A transparent, published method (for example a threshold rule) used when no learned model has met its promotion criteria."],
  ["Promotion criteria", "Pre-registered tests (independent reference, event-level holdout, uncertainty, compatibility with production input) a model must pass before it is activated."],
  ["Abstention", "An engine declines to give a result when inputs are missing, incompatible or too sparse. Nothing is estimated in their place."],
  ["Provisional / definitive", "Real-time indices (Kp, Dst) are revised later; definitive values replace them when published."],
];

export default async function Methodology() {
  const item = findByHref("/research/methodology");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="mx-auto grid max-w-[var(--content-max)] grid-cols-[minmax(0,1fr)] gap-4 p-4 lg:grid-cols-2 lg:p-6">
        <Panel>
          <PanelHeader title="What kind of value is this?" />
          <PanelBody><dl className="space-y-3 text-sm">{CLASSES.map(([k, v]) => <div key={k} className="flex gap-3"><dt className="w-24 shrink-0"><DataClassBadge value={k} /></dt><dd className="text-muted">{v}</dd></div>)}</dl></PanelBody>
        </Panel>
        <Panel>
          <PanelHeader title="Terms used in results" />
          <PanelBody><dl className="space-y-3 text-sm">{TERMS.map(([k, v]) => <div key={k}><dt className="font-medium text-fg">{k}</dt><dd className="text-muted">{v}</dd></div>)}</dl></PanelBody>
        </Panel>
        <Panel className="lg:col-span-2">
          <PanelHeader title="How results are produced" />
          <PanelBody className="space-y-2 text-sm text-muted">
            <p>Every value is fetched from a named public scientific source at request time (or from a short cache, shown as such), processed by a versioned engine, and stored with its provenance: provider, dataset, retrieval time, resolution and method.</p>
            <p>Uncertainty is reported where the method provides it (confidence intervals on trends, bootstrap intervals on evaluation metrics). Where a method does not quantify uncertainty, results say so rather than implying precision.</p>
            <p>Voyed Aether is decision support. It does not certify safety and does not replace official warnings from national meteorological, space-weather or disaster-management agencies.</p>
          </PanelBody>
        </Panel>
      </div>
    </div>
  );
}
