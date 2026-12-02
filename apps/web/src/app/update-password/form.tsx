"use client";
import { useActionState, useState } from "react";
import { Eye, EyeOff, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { FormMessage } from "@/components/auth/auth-frame";
import { PASSWORD_MIN_LENGTH } from "@/lib/auth-errors";
import { updatePassword, type UpdateState } from "./actions";

export function UpdatePasswordForm() {
  const [state, action, pending] = useActionState<UpdateState, FormData>(updatePassword, {});
  const [show, setShow] = useState(false);
  return (
    <form action={action} className="space-y-5" noValidate>
      {state.error && <FormMessage tone="error">{state.error}</FormMessage>}
      <div className="space-y-1.5">
        <Label htmlFor="password">New password</Label>
        <div className="relative">
          <Input id="password" name="password" type={show ? "text" : "password"} autoComplete="new-password" minLength={PASSWORD_MIN_LENGTH} required disabled={pending} className="pr-10" />
          <button type="button" onClick={() => setShow((s) => !s)} aria-label={show ? "Hide password" : "Show password"} className="absolute inset-y-0 right-0 flex w-10 items-center justify-center text-faint hover:text-fg">
            {show ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
          </button>
        </div>
        <p className="text-[11px] text-faint">At least {PASSWORD_MIN_LENGTH} characters, with upper- and lower-case letters and a digit.</p>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="confirm">Confirm new password</Label>
        <Input id="confirm" name="confirm" type={show ? "text" : "password"} autoComplete="new-password" required disabled={pending} />
      </div>
      <Button type="submit" className="w-full" disabled={pending}>{pending ? <><Loader2 className="animate-spin" /> Updating…</> : "Set new password"}</Button>
    </form>
  );
}
