// After `vite build` for the website demo: add the recorded data and point fonts at the site's copy.
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const here = (p) => fileURLToPath(new URL(p, import.meta.url));
const out = here("../../site/demo/");
// The footer shows the version being released, not the one the data was recorded on.
const bundle = JSON.parse(readFileSync(here("./demo.json"), "utf8"));
const version = /__version__ = "([^"]+)"/.exec(readFileSync(here("../../openleads/__init__.py"), "utf8"))?.[1];
if (version && bundle.get?.["/api/state"]) bundle.get["/api/state"].version = version;
writeFileSync(out + "demo.json", JSON.stringify(bundle));
for (const f of readdirSync(out + "assets")) {
  if (!f.endsWith(".css")) continue;
  const p = out + "assets/" + f;
  writeFileSync(p, readFileSync(p, "utf8").replaceAll("/classic/fonts/", "../../fonts/"));
}
const index = out + "index.html";
writeFileSync(index, readFileSync(index, "utf8")
  .replace("<title>OpenLeads</title>", "<title>OpenLeads live demo</title>\n    <meta name=\"description\" content=\"The OpenLeads app in your browser, on an invented workspace. No install.\" />"));
console.log("demo ready in site/demo");
