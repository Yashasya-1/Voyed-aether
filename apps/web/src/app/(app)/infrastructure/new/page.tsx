import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { RegistrationWizard } from "@/components/infrastructure/registration-wizard";
import { writableOrganisations } from "@/lib/infrastructure-server";

export const metadata: Metadata = { title: "Register Infrastructure" };

export default async function Page() {
  const item = findByHref("/infrastructure/new");
  const ctx = await requireModuleAccess(item);
  const orgs = await writableOrganisations(ctx);
  return (
    <div>
      <PageHeader item={item} />
      <div className="p-4 lg:p-6">
        {orgs.length ? <RegistrationWizard organisations={orgs} /> : <p className="text-sm text-muted">Your role cannot register infrastructure in any organisation.</p>}
      </div>
    </div>
  );
}
