/**
 * Public (browser-safe) configuration. Next.js inlines NEXT_PUBLIC_* values at
 * build time, so they must be referenced literally here.
 */
export function publicSupabaseConfig(): { url: string; anonKey: string } | null {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  if (!url || !anonKey) return null;
  return { url, anonKey };
}

export const MISSING_SUPABASE_MESSAGE =
  "Authentication is not configured. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY in apps/web/.env.local (see .env.example) and restart the server.";
