import type { Metadata } from "next";
import Link from "next/link";
import { findByHref } from "@/lib/navigation";
import { requireModuleAccess } from "@/lib/session";
import { PageHeader } from "@/components/shell/page-header";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { ROLE_LABEL } from "@/lib/roles";

export const metadata: Metadata = { title: "Settings" };

export default async function Settings() {
  const item = findByHref("/settings");
  const ctx = await requireModuleAccess(item);
  return (
    <div>
      <PageHeader item={item} />
      <div className="grid gap-3 p-4 lg:grid-cols-2 lg:p-6">
        <Panel>
          <PanelHeader title="Account" />
          <PanelBody>
            <dl className="grid grid-cols-[140px_1fr] gap-y-1.5 text-xs">
              <dt className="text-faint">Email</dt><dd>{ctx.email}</dd>
              <dt className="text-faint">Name</dt><dd>{ctx.fullName ?? "—"}</dd>
              <dt className="text-faint">Effective role</dt><dd>{ctx.role ? ROLE_LABEL[ctx.role] : "—"}</dd>
              <dt className="text-faint">Organisations</dt><dd>{ctx.memberships.map((m) => `${m.organisations?.name} (${ROLE_LABEL[m.role]})`).join(", ") || "—"}</dd>
              <dt className="text-faint">User ID</dt><dd className="num text-faint">{ctx.userId}</dd>
            </dl>
          </PanelBody>
        </Panel>
        <Panel>
          <PanelHeader title="Security" />
          <PanelBody className="space-y-3 text-xs text-muted">
            <p>To change your password, request a reset link. Completing a reset signs out all of your sessions.</p>
            <Link href="/forgot-password" className="inline-flex min-h-6 items-center text-accent hover:underline">Request password reset link</Link>
            <form action="/auth/signout" method="post"><button className="inline-flex min-h-6 items-center text-accent hover:underline">Sign out of this device</button></form>
          </PanelBody>
        </Panel>
      </div>
    </div>
  );
}
