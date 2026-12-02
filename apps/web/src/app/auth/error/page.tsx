import Link from "next/link";
import { AuthFrame } from "@/components/auth/auth-frame";

export default function AuthErrorPage() {
  return (
    <AuthFrame title="Authentication problem" subtitle="The request could not be completed.">
      <Link href="/login" className="text-sm text-accent hover:underline">Return to sign in</Link>
    </AuthFrame>
  );
}
