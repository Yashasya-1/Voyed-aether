// Phase 4.6 UI regression: every workspace at desktop / tablet / mobile, horizontal overflow, axe-core WCAG 2.x A/AA
// scan, keyboard (skip link, Ctrl+K palette, Escape), light theme, and page/console errors. Writes screenshots and a
// JSON report. Usage: node ui_phase46.mjs <outdir> [web-base-url]
import fs from "node:fs";
import { createRequire } from "node:module";
import puppeteer from "puppeteer-core";

const require = createRequire(import.meta.url);
const AXE = fs.readFileSync(require.resolve("axe-core/axe.min.js"), "utf8");
const out = process.argv[2] ?? "screens";
const WEB = process.argv[3] ?? "http://127.0.0.1:3000";
const EMAIL = process.env.UI_EMAIL ?? "admin.alpha@example.com";
const PASSWORD = process.env.UI_PASSWORD ?? "Correct-Horse-42";
fs.mkdirSync(out, { recursive: true });

// Completed analysis seeded by e2e_seed.sql with SYNTHETIC, clearly labelled values (UI fixture, not science).
const FIXTURE = "46000000-0000-4000-a000-000000000001";
const PAGES = ["/overview", "/earth", "/space", "/infrastructure", "/analysis", "/analysis/new", "/alerts", "/alerts/events", "/reports", "/research",
  "/research/validation", "/research/methodology", "/settings", "/settings/preferences", "/earth/flood-intelligence", "/space/space-weather",
  `/analysis/${FIXTURE}`, `/reports/${FIXTURE}`];
const VIEWPORTS = [["desktop", { width: 1440, height: 900 }], ["tablet", { width: 834, height: 1112, isMobile: true, hasTouch: true }],
  ["mobile", { width: 390, height: 844, isMobile: true, hasTouch: true }]];

const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome", headless: true,
  args: ["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const page = await browser.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push({ url: page.url(), msg: "pageerror: " + e.message.slice(0, 200) }));
// Basemap tiles come from tiles.maps.eox.at. This build environment cannot reach that host, so tile failures are counted separately:
// the map must then fall back to the bundled offline basemap and say so (checked below).
let tileErrors = 0;
page.on("console", (m) => {
  if (m.type() !== "error") return;
  if ((m.location()?.url ?? "").includes("tiles.maps.eox.at") || m.text().includes("tiles.maps.eox.at")) { tileErrors += 1; return; }
  errors.push({ url: page.url(), msg: m.text().slice(0, 200) });
});
page.on("requestfailed", (r) => { if (r.url().includes("tiles.maps.eox.at")) tileErrors += 1; });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const slug = (p) => p.replace(/^\//, "").replaceAll("/", "-") || "root";

await page.setViewport(VIEWPORTS[0][1]);
await page.goto(`${WEB}/login`, { waitUntil: "networkidle0" });
await page.screenshot({ path: `${out}/login-desktop.png` });
await page.type("#email", EMAIL);
await page.type("#password", PASSWORD);
const t0 = Date.now();
await Promise.all([page.waitForNavigation({ waitUntil: "load", timeout: 60000 }), page.click("button[type=submit]")]);
const report = { loginRedirect: page.url(), loginMs: Date.now() - t0, pages: {}, keyboard: {}, theme: {}, errors };

for (const p of PAGES) {
  const entry = (report.pages[p] = {});
  for (const [name, vp] of VIEWPORTS) {
    await page.setViewport(vp);
    const s = Date.now();
    const r = await page.goto(`${WEB}${p}`, { waitUntil: "load", timeout: 60000 });
    entry[`${name}_status`] = r?.status();
    entry[`${name}_loadMs`] = Date.now() - s;
    await sleep(p === "/overview" || p === "/earth" ? 5000 : 1500);
    entry[`${name}_overflowPx`] = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    await page.screenshot({ path: `${out}/${slug(p)}-${name}.png` });
    if (name === "desktop") {
      await page.addScriptTag({ content: AXE });
      const axe = await page.evaluate(async () => {
        // The WebGL globe canvas and Cesium credit widgets are third-party; everything else is scanned.
        const r = await window.axe.run({ exclude: [[".cesium-widget"], [".cesium-viewer-bottom"]] }, { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] } });
        return r.violations.map((v) => ({ id: v.id, impact: v.impact, nodes: v.nodes.length, sample: v.nodes[0]?.target?.join(" ") }));
      });
      entry.axe = axe;
      entry.h1 = await page.evaluate(() => [...document.querySelectorAll("h1")].map((h) => h.textContent?.trim()).slice(0, 2));
    }
  }
}

// standard results template and printable report render the fixture's sections
await page.setViewport(VIEWPORTS[0][1]);
await page.goto(`${WEB}/analysis/${FIXTURE}`, { waitUntil: "load" });
await sleep(2500);
report.results = await page.evaluate(() => ["What we found", "Read with these limitations", "Evidence", "Infrastructure implications", "Suggested next steps", "Advanced details"]
  .map((t) => [t, document.body.innerText.toLowerCase().includes(t.toLowerCase())]));
await page.goto(`${WEB}/reports/${FIXTURE}`, { waitUntil: "load" });
await sleep(2500);
report.report = await page.evaluate(() => ["Scientific analysis report", "Summary", "Inputs", "Results and evidence", "Limitations", "Use of this report"]
  .map((t) => [t, document.body.innerText.toLowerCase().includes(t.toLowerCase())]));
await page.emulateMediaType("print");
await page.screenshot({ path: `${out}/report-print-preview.png`, fullPage: true });
await page.emulateMediaType("screen");

// basemap: picker present on the Earth workspace; when tiles are unreachable the offline fallback is announced
await page.goto(`${WEB}/earth`, { waitUntil: "load" });
await sleep(9000);
report.basemap = await page.evaluate(() => ({
  picker: !!document.querySelector('select[aria-label="Basemap"]'),
  options: [...document.querySelectorAll('select[aria-label="Basemap"] option')].map((o) => o.textContent),
  fallbackNote: [...document.querySelectorAll('[role="status"]')].some((e) => e.textContent?.includes("offline basemap")),
  attribution: document.body.innerText.includes("EOX") || document.body.innerText.includes("Natural Earth"),
}));
report.basemap.tileErrors = tileErrors;
await page.screenshot({ path: `${out}/earth-basemap.png` });

// keyboard: skip link is the first focusable element and moves focus to <main>
await page.setViewport(VIEWPORTS[0][1]);
await page.goto(`${WEB}/overview`, { waitUntil: "load" });
await page.keyboard.press("Tab");
report.keyboard.firstFocus = await page.evaluate(() => document.activeElement?.textContent?.trim());
await page.keyboard.press("Enter");
report.keyboard.afterSkip = await page.evaluate(() => document.activeElement?.id || document.activeElement?.tagName);
// command palette
await page.keyboard.down("Control"); await page.keyboard.press("k"); await page.keyboard.up("Control");
await sleep(300);
report.keyboard.paletteOpen = await page.evaluate(() => !!document.querySelector('[role=dialog][aria-label="Search and commands"]'));
await page.keyboard.type("flood");
await sleep(600);
report.keyboard.paletteResults = await page.evaluate(() => [...document.querySelectorAll("[role=option]")].map((o) => o.textContent?.trim()).slice(0, 5));
await page.screenshot({ path: `${out}/command-palette.png` });
await page.keyboard.press("Escape");
await sleep(200);
report.keyboard.paletteClosedByEscape = await page.evaluate(() => !document.querySelector('[role=dialog][aria-label="Search and commands"]'));

// theme: switch to light through the preferences page, verify it persists across navigation
await page.goto(`${WEB}/settings/preferences`, { waitUntil: "load" });
await page.click('input[name=theme][value=light]').catch(async () => page.evaluate(() => document.querySelector('input[name=theme][value=light]')?.click()));
await sleep(300);
await page.goto(`${WEB}/overview`, { waitUntil: "load" });
await sleep(4000);
report.theme.afterReload = await page.evaluate(() => document.documentElement.dataset.theme);
await page.screenshot({ path: `${out}/overview-light-desktop.png` });
await page.addScriptTag({ content: AXE });
report.theme.lightAxe = await page.evaluate(async () => (await window.axe.run({ exclude: [[".cesium-widget"], [".cesium-viewer-bottom"]] },
  { runOnly: { type: "tag", values: ["wcag2aa"] } })).violations.map((v) => ({ id: v.id, nodes: v.nodes.length, sample: v.nodes[0]?.target?.join(" ") })));
await page.evaluate(() => localStorage.removeItem("va-preferences"));

fs.writeFileSync(`${out}/ui_phase46_report.json`, JSON.stringify(report, null, 2));
const axeTotal = Object.values(report.pages).reduce((n, e) => n + (e.axe?.length ?? 0), 0);
const overflow = Object.entries(report.pages).flatMap(([p, e]) => VIEWPORTS.filter(([n]) => e[`${n}_overflowPx`] > 0).map(([n]) => `${p}@${n}:${e[`${n}_overflowPx`]}`));
console.log(JSON.stringify({ basemap: report.basemap, results: report.results, report: report.report, loginRedirect: report.loginRedirect, axeViolationTypes: axeTotal, overflow, keyboard: report.keyboard, theme: report.theme.afterReload,
  lightAxe: report.theme.lightAxe.length, errors: errors.length }, null, 2));
await browser.close();
// Gate: any WCAG violation, horizontal overflow, broken keyboard flow or page error (other than the providers the e2e
// harness deliberately blocks, which answer 503) fails the run.
const unexpected = errors.filter((e) => !/status of 503/.test(e.msg));
if (axeTotal || overflow.length || report.theme.lightAxe.length || !report.keyboard.paletteOpen || !report.keyboard.paletteClosedByEscape
    || report.keyboard.afterSkip !== "main" || unexpected.length || !report.basemap.picker || !report.basemap.attribution
    || (report.basemap.tileErrors > 0 && !report.basemap.fallbackNote) || ![...report.results, ...report.report].every(([, ok]) => ok)) {
  console.error("UI regression gate FAILED", JSON.stringify(unexpected.slice(0, 5)));
  process.exitCode = 1;
}
