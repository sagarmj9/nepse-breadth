// Makes dist/, the files Cloudflare serves: every page and data file, plus sync.js in each page.
// Anything new in the repository is locked behind the login unless worker.js lists it as public.
import { cpSync, mkdirSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const OUT = join(ROOT, "dist");
const FOLDERS = ["data", "kr", "styles", "vendor"];
// only the daily scripts read these; no page does
const SKIP = new Set(["data/history_prices.csv", "data/history_turnover.csv", "data/kr/prices"]);

rmSync(OUT, { recursive: true, force: true });
mkdirSync(OUT);
const pages = readdirSync(ROOT).filter((f) => f.endsWith(".html"));
for (const name of [...FOLDERS, ...pages]) {
  cpSync(join(ROOT, name), join(OUT, name), { recursive: true, filter: (from) => !SKIP.has(relative(ROOT, from).replaceAll("\\", "/")) });
}
cpSync(join(ROOT, "cloudflare", "sync.js"), join(OUT, "sync.js"));

let files = 0;
for (const entry of readdirSync(OUT, { recursive: true, withFileTypes: true })) {
  if (!entry.isFile()) continue;
  files++;
  const path = join(entry.parentPath, entry.name);
  if (statSync(path).size > 25 * 1024 * 1024) throw new Error("Too big for Cloudflare (25 MiB a file): " + relative(OUT, path));
  if (!path.endsWith(".html")) continue;
  const html = readFileSync(path, "utf8");
  if (!html.includes("<head>")) throw new Error("No <head> in " + relative(OUT, path));
  writeFileSync(path, html.replace("<head>", '<head>\n<script src="/sync.js"></script>'));
}
if (files > 20000) throw new Error(files + " files; Cloudflare's free plan allows 20,000");
console.log("dist/ ready: " + files + " files");
