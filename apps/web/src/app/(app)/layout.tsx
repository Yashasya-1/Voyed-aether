import { AppShell } from "@/components/shell/app-shell";
import { Topbar } from "@/components/shell/topbar";
import { navigationFor } from "@/lib/navigation";
import { requireSession } from "@/lib/session";

export const dynamic = "force-dynamic";

export default async function AuthenticatedLayout({ children }: { children: React.ReactNode }) {
  const ctx = await requireSession();
  if (!ctx.role) {
    return (
      <main className="flex min-h-dvh items-center justify-center p-6">
        <div className="max-w-md rounded border border-line bg-panel p-6 text-sm">
          <h1 className="text-base font-semibold">No organisation access</h1>
          <p className="mt-2 text-muted">Your account ({ctx.email}) is not a member of any organisation yet. Ask your organisation administrator to add you.</p>
          <form action="/auth/signout" method="post" className="mt-4"><button className="text-accent hover:underline">Sign out</button></form>
        </div>
      </main>
    );
  }
  return <AppShell sections={navigationFor(ctx.role)} topbar={<Topbar ctx={ctx} />}>{children}</AppShell>;
}
