// Production smoke test — run it YOURSELF, on your own computer, against the live deployment, with your own account.
// It is read-only: it signs in, opens pages and calls read endpoints through the web app's authenticated bridge.
// It never submits analyses, never changes data, and runs once (it is not a keep-alive).
//
//   cd tests/e2e && npm install
//   PROD_WEB=https://voyed-aether.vercel.app PROD_EMAIL=you@example.com PROD_PASSWORD='…' node prod_smoke.mjs
//
// Credentials are read from the environment only and never printed or written to disk.
import puppeteer from "puppeteer-core";

const WEB = (process.env.PROD_WEB ?? "https://voyed-aether.vercel.app").replace(/\/$/, "");
const EMAIL = process.env.PROD_EMAIL, PASSWORD = process.env.PROD_PASSWORD;
const CHROME = process.env.CHROME_PATH ?? (process.platform === "win32" ? "C:/Program Files/Google/Chrome/Application/chrome.exe"
  : process.platform === "darwin" ? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" : "/usr/bin/google-chrome");
if (!EMAIL || !PASSWORD) { console.error("Set PROD_EMAIL and PROD_PASSWORD (your own account)."); process.exit(2); }

const results = [];
const check = (name, ok, detail = "") => { results.push({ name, ok }); console.log(`${ok ? "PASS" : "FAIL"}  ${name}${detail ? `  — ${detail}` : ""}`); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const browser = await puppeteer.launch({ executablePath: CHROME, headless: true });
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 900 });
const bridge = (path) => page.evaluate(async (p) => { const r = await fetch(`/api/aether/${p}`, { cache: "no-store" }); let b = null; try { b = await r.json(); } catch { /* not JSON */ } return { status: r.status, body: b }; }, path);

try {
  const r = await page.goto(`${WEB}/login`, { waitUntil: "load", timeout: 60000 });
  check("login page loads over HTTPS", r?.status() === 200 && WEB.startsWith("https://"), String(r?.status()));
  await page.type("#email", EMAIL);
  await page.type("#password", PASSWORD);
  await Promise.all([page.waitForNavigation({ waitUntil: "load", timeout: 60000 }), page.click("button[type=submit]")]);
  check("sign-in lands on /overview", new URL(page.url()).pathname === "/overview", new URL(page.url()).pathname);

  // Backend: Render free instances sleep after 15 idle minutes; allow one cold start (up to ~2 minutes), once.
  let health = await bridge("health");
  const t0 = Date.now();
  while (health.status !== 200 && Date.now() - t0 < 150000) { await sleep(10000); health = await bridge("health"); }
  check("API answers its health check (after any cold start)", health.status === 200, `${health.status} after ${Math.round((Date.now() - t0) / 1000)} s`);
  check("API version is 0.4.8", health.body?.version === "0.4.8", String(health.body?.version));

  const sys = await bridge("v1/system/status");
  check("system status via authenticated bridge", sys.status === 200 && sys.body?.api?.status === "operational", String(sys.status));
  check("job worker reports a mode", typeof sys.body?.jobs?.mode === "string", JSON.stringify(sys.body?.jobs ?? null).slice(0, 120));
  const dep = await bridge("v1/earth-ai/deployments");
  check("database upgraded to v0.4.6 schema (model deployments readable)", dep.status === 200 && dep.body?.status === "ok",
    dep.body?.status === "not_available" ? "run database/supabase_upgrade_to_v0_4_6.sql in the Supabase SQL editor" : String(dep.status));
  const eng = await bridge("v1/earth-ai/engines");
  check("engines report scientific and operational status", Array.isArray(eng.body?.engines) && eng.body.engines.every((e) => e.scientific_status && e.operational_status));
  const unbridged = await bridge("v1/admin/diagnostics");
  check("bridge refuses endpoints outside its allow-list", unbridged.status === 404, String(unbridged.status));

  for (const [path, marker] of [["/overview", "What needs attention"], ["/earth", "Find a place"], ["/space", "Space weather now"], ["/infrastructure", "Your registered"],
    ["/analysis", "Recent"], ["/alerts", "Unacknowledged alerts"], ["/reports", "Completed analyses"], ["/research", "Earth engines"], ["/settings", "Account"]]) {
    const p = await page.goto(`${WEB}${path}`, { waitUntil: "load", timeout: 60000 });
    const text = await page.evaluate(() => document.body.innerText);
    check(`page ${path}`, p?.status() === 200 && text.includes(marker), String(p?.status()));
  }
  const legacy = await page.goto(`${WEB}/dashboard`, { waitUntil: "load" });
  check("legacy /dashboard redirects to /overview", new URL(page.url()).pathname === "/overview", String(legacy?.status()));
  const secrets = await page.evaluate(() => document.documentElement.outerHTML);
  check("no service-role key or backend URL in the page", !/service_role|SUPABASE_SERVICE_ROLE_KEY|AETHER_API_URL/.test(secrets));

  await page.goto(`${WEB}/settings`, { waitUntil: "load" });
  await Promise.all([page.waitForNavigation({ waitUntil: "load", timeout: 30000 }), page.evaluate(() => [...document.querySelectorAll("form[action='/auth/signout'] button")][0]?.click())]);
  const after = await page.goto(`${WEB}/overview`, { waitUntil: "load" });
  check("after sign-out, protected pages return to login", new URL(page.url()).pathname === "/login", String(after?.status()));
} catch (e) {
  check("smoke run completed without an exception", false, String(e?.message ?? e).slice(0, 200));
} finally {
  await browser.close();
}
const failed = results.filter((r) => !r.ok).length;
console.log(`\n${results.length - failed}/${results.length} production smoke checks passed`);
process.exitCode = failed ? 1 : 0;
