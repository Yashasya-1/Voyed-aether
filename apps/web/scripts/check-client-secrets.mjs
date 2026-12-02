// Acceptance test: "Secrets are not exposed to the browser."
// Scans the client bundle (.next/static) for server-only variable names and,
// when provided, for canary VALUES of server-only variables used during build.
import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";

const dir = path.resolve(".next/static");
const forbiddenNames = ["SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_JWT_SECRET", "AETHER_API_URL", "service_role_key"];
const canaries = (process.env.SECRET_CANARIES || "").split(",").map((s) => s.trim()).filter(Boolean);
const hits = [];
let files = 0;
const walk = (d) => {
  for (const f of readdirSync(d)) {
    const p = path.join(d, f);
    if (statSync(p).isDirectory()) walk(p);
    else if (/\.(js|css|json|html|txt|map)$/.test(f)) {
      files++;
      const text = readFileSync(p, "utf8");
      for (const n of [...forbiddenNames, ...canaries]) if (text.includes(n)) hits.push(`${path.relative(dir, p)} contains "${n.slice(0, 12)}…"`);
    }
  }
};
walk(dir);
if (hits.length) {
  console.error("Secret exposure check FAILED:\n" + hits.join("\n"));
  process.exit(1);
}
console.log(`Secret exposure check passed: ${files} client files scanned, ${forbiddenNames.length + canaries.length} patterns, 0 hits.`);
