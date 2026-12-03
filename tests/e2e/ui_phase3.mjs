// Phase 3 browser check: renders infrastructure pages with the real (test) database behind the stack, captures screenshots.
import puppeteer from "puppeteer-core";
import { readFileSync } from "node:fs";
const WEB = "http://127.0.0.1:3000";
const out = process.argv[2];
const assetId = readFileSync(process.argv[3], "utf8").trim();
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome", headless: true,
  args: ["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const page = await browser.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push("pageerror: " + e.message));
await page.setViewport({ width: 1440, height: 1000 });
await page.goto(`${WEB}/login`, { waitUntil: "networkidle0" });
await page.type("#email", "admin.alpha@example.com");
await page.type("#password", "Correct-Horse-42");
await Promise.all([page.waitForNavigation({ waitUntil: "load", timeout: 30000 }), page.click("button[type=submit]")]);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
const result = {};
async function shot(name, path, ms = 4000) {
  await page.goto(WEB + path, { waitUntil: "load" });
  await wait(ms);
  await page.screenshot({ path: `${out}/${name}.png` });
  result[name] = await page.evaluate(() => ({ canvas: !!document.querySelector(".cesium-widget canvas"), text: document.body.innerText.slice(0, 0) }));
}
await shot("p3-01-overview", "/infrastructure", 7000);
await shot("p3-02-terrestrial-list", "/infrastructure/terrestrial", 3000);
await shot("p3-03-asset-overview", `/infrastructure/assets/${assetId}`, 7000);
for (const [tab, name] of [["Engineering specifications", "p3-04-asset-engineering"], ["Thresholds", "p3-05-asset-thresholds"], ["Alerts", "p3-06-asset-alerts"], ["Environmental exposure", "p3-07-asset-exposure"]]) {
  await page.evaluate((t) => [...document.querySelectorAll('[role="tab"]')].find((b) => b.textContent === t)?.click(), tab);
  await wait(tab === "Environmental exposure" ? 300 : 1500);
  if (tab === "Environmental exposure") { await page.evaluate(() => [...document.querySelectorAll("button")].find((b) => b.textContent?.includes("Run assessment"))?.click()); await wait(6000); }
  await page.screenshot({ path: `${out}/${name}.png` });
}
result.exposureHonest = await page.evaluate(() => document.body.innerText.includes("Assessment failed") || document.body.innerText.includes("Threshold evaluation"));
// Registration wizard: step 1 → step 2 (globe picker)
await page.goto(WEB + "/infrastructure/new", { waitUntil: "load" });
await page.waitForSelector("#cat option[value=solar_farm]", { timeout: 20000 });
await page.select("#cat", "solar_farm");
await page.type("#name", "UI test farm (HYPOTHETICAL)");
await page.screenshot({ path: `${out}/p3-08-wizard-step1.png` });
await page.evaluate(() => [...document.querySelectorAll("button")].find((b) => b.textContent?.trim().startsWith("Next"))?.click());
await page.waitForSelector(".cesium-widget canvas", { timeout: 45000 });
await wait(4000);
const box = await page.$eval(".cesium-widget canvas", (c) => { const r = c.getBoundingClientRect(); return { x: r.x + r.width / 2, y: r.y + r.height / 2 }; });
await page.mouse.click(box.x, box.y);
await wait(1000);
await page.screenshot({ path: `${out}/p3-09-wizard-location.png` });
result.wizardPointPlaced = await page.evaluate(() => /1 vertex/.test(document.body.innerText));
await shot("p3-10-monitoring", "/infrastructure/monitoring", 2500);
await shot("p3-11-alerts", "/infrastructure/alerts", 2500);
await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
await page.goto(`${WEB}/infrastructure/assets/${assetId}`, { waitUntil: "load" });
await wait(4000);
result.mobileOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
await page.screenshot({ path: `${out}/p3-12-asset-mobile.png` });
console.log(JSON.stringify({ ...result, errors: errors.slice(0, 8) }, null, 1));
await browser.close();
