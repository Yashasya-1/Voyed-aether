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
const shots = {};
for (const [name, path, wait] of [["p2-01-space-weather", "/space/space-weather", 6000], ["p2-02-solar-observatory", "/space/solar-observatory", 5000],
  ["p2-03-scientific-workspace", "/research/scientific-workspace", 3000], ["p2-05-orbital", "/space/orbital-monitoring", 3000]]) {
  await page.goto(WEB + path, { waitUntil: "load" });
  await new Promise((r) => setTimeout(r, wait));
  await page.screenshot({ path: `${out}/${name}.png`, fullPage: false });
  shots[name] = await page.evaluate(() => ({ unavailable: (document.body.innerText.match(/unavailable/gi) || []).length, fabricatedNumbers: !!document.body.innerText.match(/Latest Kp\s+\d/) }));
}
await page.goto(WEB + "/earth/atmospheric-analysis", { waitUntil: "load" });
await new Promise((r) => setTimeout(r, 1500));
await page.click("button.w-full");
await new Promise((r) => setTimeout(r, 4000));
await page.screenshot({ path: `${out}/p2-04-atmospheric.png` });
await page.goto(WEB + "/dashboard?view=earth", { waitUntil: "load" });
await page.waitForSelector(".cesium-widget canvas", { timeout: 45000 });
await new Promise((r) => setTimeout(r, 5000));
await page.click('button[aria-label="Layers"]');
await new Promise((r) => setTimeout(r, 1500));
await page.screenshot({ path: `${out}/p2-06-globe-layers.png` });
const globe = await page.evaluate(() => ({ canvas: !!document.querySelector(".cesium-widget canvas"), layerUnavailable: document.body.innerText.includes("Layer unavailable") }));
await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
await page.goto(WEB + "/space/space-weather", { waitUntil: "load" });
await new Promise((r) => setTimeout(r, 4000));
const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
await page.screenshot({ path: `${out}/p2-07-space-weather-mobile.png` });
console.log(JSON.stringify({ shots, globe, mobileOverflow: overflow, errors: errors.slice(0, 8) }, null, 1));
await browser.close();
