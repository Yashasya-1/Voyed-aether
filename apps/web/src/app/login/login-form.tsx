"use client";
import { useActionState, useState } from "react";
import Link from "next/link";
import { Eye, EyeOff, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { FormMessage } from "@/components/auth/auth-frame";
import { signIn, type LoginState } from "./actions";

export function LoginForm({ next, notice }: { next: string; notice?: string | null }) {
  const [state, action, pending] = useActionState<LoginState, FormData>(signIn, {});
  const [show, setShow] = useState(false);
  return (
    <form action={action} className="space-y-5" noValidate>
      <input type="hidden" name="next" value={next} />
      {notice && !state.error && <FormMessage tone="info">{notice}</FormMessage>}
      {state.error && <FormMessage tone="error">{state.error}</FormMessage>}
      <div className="space-y-1.5">
        <Label htmlFor="email">Email address</Label>
        <Input id="email" name="email" type="email" autoComplete="username" inputMode="email" required autoFocus
          defaultValue={state.email} aria-invalid={!!state.error} disabled={pending} />
      </div>
      <div className="space-y-1.5">
        <div className="flex items-center justify-between">
          <Label htmlFor="password">Password</Label>
          <Link href="/forgot-password" className="inline-flex min-h-6 items-center text-xs text-accent hover:underline">Forgot password?</Link>
        </div>
        <div className="relative">
          <Input id="password" name="password" type={show ? "text" : "password"} autoComplete="current-password" required
            aria-invalid={!!state.error} disabled={pending} className="pr-10" />
          <button type="button" onClick={() => setShow((s) => !s)} aria-label={show ? "Hide password" : "Show password"} aria-pressed={show}
            className="absolute inset-y-0 right-0 flex w-10 items-center justify-center text-faint hover:text-fg">
            {show ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
          </button>
        </div>
      </div>
      <label className="flex cursor-pointer items-center gap-2 text-xs text-muted select-none">
        <input type="checkbox" name="remember" defaultChecked className="size-3.5 accent-[var(--color-accent)]" disabled={pending} />
        Keep me signed in on this device
      </label>
      <Button type="submit" className="w-full" disabled={pending}>
        {pending ? (<><Loader2 className="animate-spin" /> Signing in…</>) : "Sign in"}
      </Button>
      <p className="text-center text-[11px] text-faint">Access is by invitation. Contact your organisation administrator for an account.</p>
    </form>
  );
}
