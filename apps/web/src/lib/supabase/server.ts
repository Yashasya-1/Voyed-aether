import "server-only";
import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";
import { publicSupabaseConfig } from "@/lib/env";
import { REMEMBER_COOKIE, applyRememberPreference } from "./cookies";

/** Per-request Supabase client bound to the user's cookies (RLS applies). */
export async function createSupabaseServerClient() {
  const cfg = publicSupabaseConfig();
  if (!cfg) return null;
  const store = await cookies();
  const remember = store.get(REMEMBER_COOKIE)?.value !== "0";
  return createServerClient(cfg.url, cfg.anonKey, {
    cookies: {
      getAll: () => store.getAll(),
      setAll: (toSet) => {
        try {
          toSet.forEach(({ name, value, options }) => store.set(name, value, applyRememberPreference(options, remember)));
        } catch {
          // Called from a Server Component where cookies are read-only; proxy.ts refreshes sessions.
        }
      },
    },
  });
}
