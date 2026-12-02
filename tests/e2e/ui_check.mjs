import puppeteer from "puppeteer-core";
const WEB = "http://127.0.0.1:3000";
const out = process.argv[2];
const browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || "/usr/bin/google-chrome", headless: true,
  args: ["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const page = await browser.newPage();
const errors = [];
page.on("pageerror", (e) => errors.push("pageerror: " + e.message));
page.on("console", (m) => { if (m.type() === "error") errors.push("console: " + m.text().slice(0, 160)); });
await page.setViewport({ width: 1440, height: 900 });
await page.goto(`${WEB}/login`, { waitUntil: "networkidle0" });
await page.screenshot({ path: `${out}/01-login-desktop.png` });
// invalid credentials through the real form
await page.type("#email", "admin.alpha@example.com");
await page.type("#password", "wrong-password");
await page.click("button[type=submit]");
await page.waitForSelector("[role=alert]", { timeout: 15000 });
const alertText = await page.$eval("[role=alert]", (e) => e.textContent);
await page.screenshot({ path: `${out}/02-login-invalid.png` });
// valid login
await page.$eval("#password", (e) => (e.value = ""));
await page.type("#password", "Correct-Horse-42");
await Promise.all([page.waitForNavigation({ waitUntil: "networkidle0", timeout: 30000 }), page.click("button[type=submit]")]);
const url = page.url();
await page.waitForSelector(".cesium-widget canvas", { timeout: 45000 }).catch(() => null);
await new Promise((r) => setTimeout(r, 7000));
const globe = await page.evaluate(() => {
  const c = document.querySelector(".cesium-widget canvas");
  return { canvas: !!c, w: c?.width ?? 0, h: c?.height ?? 0, fallback: document.body.innerText.includes("3D globe unavailable"),
    legend: document.body.innerText.match(/Satellites unavailable[^\n]*|SGP4 from CelesTrak[^\n]*/)?.[0] ?? null };
});
await page.screenshot({ path: `${out}/03-dashboard-desktop.png` });
await page.goto(`${WEB}/space/space-weather`, { waitUntil: "load" });
await page.screenshot({ path: `${out}/04-space-weather.png` });
await page.goto(`${WEB}/earth/flood-intelligence`, { waitUntil: "load" });
await page.screenshot({ path: `${out}/05-module-status.png` });
await page.setViewport({ width: 390, height: 844, isMobile: true, hasTouch: true });
await page.goto(`${WEB}/dashboard`, { waitUntil: "load" });
await new Promise((r) => setTimeout(r, 4000));
const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
await page.screenshot({ path: `${out}/06-dashboard-mobile.png` });
console.log(JSON.stringify({ alertText, urlAfterLogin: url, globe, mobileHorizontalOverflowPx: overflow, errors: errors.slice(0, 12) }, null, 2));
await browser.close();
