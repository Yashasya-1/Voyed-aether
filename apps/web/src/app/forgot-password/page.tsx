import type { Metadata } from "next";
import { AuthFrame } from "@/components/auth/auth-frame";
import { ForgotForm } from "./form";

export const metadata: Metadata = { title: "Reset password" };

export default function ForgotPasswordPage() {
  return (
    <AuthFrame title="Reset your password" subtitle="We will email you a single-use link to choose a new password.">
      <ForgotForm />
    </AuthFrame>
  );
}
