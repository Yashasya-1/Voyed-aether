/**
 * "Remember me": when the user opts out, auth cookies are written as session
 * cookies (no Max-Age/Expires) so the browser discards them on close. The
 * refresh token itself is still managed and revocable by Supabase Auth.
 */
export const REMEMBER_COOKIE = "va-remember";
export const ACTIVE_ORG_COOKIE = "va-org";

export type CookieOptions = { maxAge?: number; expires?: Date; [k: string]: unknown };

export function applyRememberPreference<T extends CookieOptions>(options: T, remember: boolean): T {
  if (remember) return options;
  const rest = { ...options };
  delete rest.maxAge;
  delete rest.expires;
  return rest;
}
