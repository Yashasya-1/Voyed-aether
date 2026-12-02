// Signs in through @supabase/ssr exactly as the web server does and prints the
// resulting auth cookies, so HTTP-level tests can act as a signed-in browser.
import { createServerClient } from "@supabase/ssr";
const [url, key, email, password] = process.argv.slice(2);
const jar = new Map();
const sb = createServerClient(url, key, {
  cookies: { getAll: () => [...jar].map(([name, value]) => ({ name, value })), setAll: (c) => c.forEach(({ name, value }) => (value ? jar.set(name, value) : jar.delete(name))) },
});
const { error } = await sb.auth.signInWithPassword({ email, password });
await new Promise((r) => setTimeout(r, 50));
console.log(JSON.stringify({ error: error ? { code: error.code, status: error.status } : null, cookies: Object.fromEntries(jar) }));
