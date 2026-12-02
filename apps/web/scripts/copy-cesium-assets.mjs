// Copies CesiumJS static runtime assets (workers, widgets, bundled Natural Earth
// imagery) into public/cesium so the globe works without a Cesium ion token.
import { cpSync, existsSync, mkdirSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const src = path.join(root, "node_modules", "cesium", "Build", "Cesium");
const dest = path.join(root, "public", "cesium");
if (!existsSync(src)) {
  console.warn("[cesium] package not installed yet; skipping asset copy");
  process.exit(0);
}
mkdirSync(dest, { recursive: true });
for (const dir of ["Workers", "ThirdParty", "Assets", "Widgets"]) {
  cpSync(path.join(src, dir), path.join(dest, dir), { recursive: true });
}
console.log(`[cesium] runtime assets copied to ${path.relative(root, dest)}`);
