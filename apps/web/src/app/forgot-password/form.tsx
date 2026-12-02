"use client";
import { useActionState } from "react";
import Link from "next/link";
import { Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { FormMessage } from "@/components/auth/auth-frame";
import { requestReset, type ForgotState } from "./actions";

export function ForgotForm() {
  const [state, action, pending] = useActionState<ForgotState, FormData>(requestReset, {});
  if (state.sent)
    return (
      <div className="space-y-5">
        <FormMessage tone="success">If an account exists for that address, a password-reset link has been sent. The link expires after a short time.</FormMessage>
        <Link href="/login" className="text-sm text-accent hover:underline">Return to sign in</Link>
      </div>
    );
  return (
    <form action={action} className="space-y-5" noValidate>
      {state.error && <FormMessage tone="error">{state.error}</FormMessage>}
      <div className="space-y-1.5">
        <Label htmlFor="email">Email address</Label>
        <Input id="email" name="email" type="email" autoComplete="email" required autoFocus disabled={pending} />
      </div>
      <Button type="submit" className="w-full" disabled={pending}>{pending ? <><Loader2 className="animate-spin" /> Sending…</> : "Send reset link"}</Button>
      <Link href="/login" className="block text-center text-xs text-muted hover:text-fg">Back to sign in</Link>
    </form>
  );
}
