// Phase 4 browser check: Earth AI pages against the real (test) database; captures screenshots, page errors and mobile overflow.
import puppeteer from "puppeteer-core";
const WEB = "http://127.0.0.1:3000";
const out = process.argv[2];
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
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: false });
}
await shot("p4-01-earth-ai-overview", "/earth/earth-ai", 3000);
await shot("p4-02-flood-workspace", "/earth/flood-intelligence?bbox=91.0,26.0,91.1,26.1&event_date=2024-07-03", 6000);
// Submit the flood job from the UI and wait for the honest outcome
await page.evaluate(() => [...document.querySelectorAll("button")].find((b) => b.textContent === "Run analysis")?.click());
for (let i = 0; i < 40; i++) { await wait(1000); if (/failed|completed|cancelled/i.test(await page.evaluate(() => document.body.innerText))) break; }
await page.screenshot({ path: `${out}/p4-03-flood-job-outcome.png` });
result.floodJobOutcomeShown = await page.evaluate(() => /failed|completed/i.test(document.body.innerText));
await shot("p4-04-model-registry", "/research/model-registry", 2500);
await page.evaluate(() => [...document.querySelectorAll("tr")].find((r) => r.textContent?.includes("fld001-sar-splitbased-otsu-vh"))?.click());
await wait(2000);
await page.screenshot({ path: `${out}/p4-05-model-detail-evaluations.png` });
result.realEvaluationShown = await page.evaluate(() => document.body.innerText.includes("Sen1Floods11"));
await shot("p4-06-model-performance", "/research/model-performance", 2500);
await shot("p4-07-historical-events", "/earth/historical-events", 2500);
await shot("p4-08-forecast-workspace", "/earth/forecast-workspace", 4000);
await shot("p4-09-extreme-weather", "/earth/extreme-weather", 4000);
await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
await page.goto(`${WEB}/earth/flood-intelligence`, { waitUntil: "load" });
await wait(4000);
result.mobileOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
await page.screenshot({ path: `${out}/p4-10-flood-mobile.png` });
console.log(JSON.stringify({ ...result, errors: errors.slice(0, 8) }, null, 1));
await browser.close();
