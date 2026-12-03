import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { ValidationView } from "@/components/research/capabilities";

export const metadata: Metadata = { title: "Validation & experiments" };

export default async function Page() {
  const item = findByHref("/research/validation");
  await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="mx-auto max-w-[var(--content-max)] p-4 lg:p-6"><ValidationView /></div>
    </div>
  );
}
