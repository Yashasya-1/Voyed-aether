import type { Metadata } from "next";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { ModelPerformance } from "@/components/earth-ai/catalogue-views";

export const metadata: Metadata = { title: "Model Performance" };

export default async function Page() {
  const item = findByHref("/research/model-performance");
  await requireModuleAccess(item);
  return (<div><PageHeader item={item} /><div className="p-4 lg:p-6"><ModelPerformance /></div></div>);
}
