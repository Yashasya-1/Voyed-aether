import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody } from "@/components/ui/panel";
import { PreferencesForm } from "@/components/settings/preferences-form";

export const metadata: Metadata = { title: "Preferences" };

export default async function PreferencesPage() {
  const item = findByHref("/settings/preferences");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} showStatus={false} />
      <div className="max-w-3xl p-4 lg:p-6">
        <Panel><PanelBody className="p-5"><PreferencesForm /></PanelBody></Panel>
      </div>
    </div>
  );
}
