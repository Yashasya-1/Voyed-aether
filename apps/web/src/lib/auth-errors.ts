/** Map Supabase Auth errors to user-facing messages that do not leak account existence. */
export function authErrorMessage(err: { code?: string; status?: number; message?: string } | null | undefined): string {
  if (!err) return "Sign-in failed. Please try again.";
  const code = err.code ?? "";
  if (code === "invalid_credentials" || /invalid login credentials/i.test(err.message ?? "")) return "Incorrect email address or password.";
  if (code === "email_not_confirmed") return "Your account has not been activated yet. Use the link in your invitation email.";
  if (code === "over_request_rate_limit" || code === "over_email_send_rate_limit" || err.status === 429)
    return "Too many attempts. Please wait a few minutes and try again.";
  if (code === "user_banned") return "This account has been suspended. Contact your administrator.";
  if (code === "weak_password") return "Password does not meet the security requirements.";
  if (code === "same_password") return "New password must be different from the current password.";
  if (err.status && err.status >= 500) return "The authentication service is temporarily unavailable. Please try again shortly.";
  return "Sign-in failed. Please try again.";
}

export const PASSWORD_MIN_LENGTH = 12;

export function validateNewPassword(pw: string, confirm: string): string | null {
  if (pw.length < PASSWORD_MIN_LENGTH) return `Password must be at least ${PASSWORD_MIN_LENGTH} characters.`;
  if (!/[a-z]/.test(pw) || !/[A-Z]/.test(pw) || !/[0-9]/.test(pw)) return "Use upper- and lower-case letters and at least one digit.";
  if (pw !== confirm) return "Passwords do not match.";
  return null;
}
