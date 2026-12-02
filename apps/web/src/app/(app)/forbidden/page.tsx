import Link from "next/link";
import { ShieldX } from "lucide-react";

export default function Forbidden() {
  return (
    <div className="p-6">
      <div className="max-w-lg rounded border border-line bg-panel p-6">
        <ShieldX className="size-6 text-alert" />
        <h1 className="mt-3 text-base font-semibold">Access restricted</h1>
        <p className="mt-1 text-sm text-muted">Your role does not include this module. The server enforced this decision; contact your organisation administrator if you need access.</p>
        <Link href="/dashboard" className="mt-4 inline-block text-sm text-accent hover:underline">Return to Mission Control</Link>
      </div>
    </div>
  );
}
