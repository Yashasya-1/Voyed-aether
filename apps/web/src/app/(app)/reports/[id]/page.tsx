import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { ReportDocument } from "@/components/reports/report-document";

export const metadata: Metadata = { title: "Report" };

export default async function Report({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^[0-9a-fA-F-]{36}$/.test(id)) notFound();
  const ctx = await requireModuleAccess(findByHref("/reports"));
  const org = ctx.memberships.find((m) => m.organisation_id === ctx.activeOrgId)?.organisations?.name ?? null;
  return <div className="p-4 lg:p-6"><ReportDocument id={id} organisation={org} /></div>;
}
