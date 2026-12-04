// After `vite build` for the website demo: add the recorded data and point fonts at the site's copy.
import { copyFileSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const here = (p) => fileURLToPath(new URL(p, import.meta.url));
const out = here("../../site/demo/");
copyFileSync(here("./demo.json"), out + "demo.json");
for (const f of readdirSync(out + "assets")) {
  if (!f.endsWith(".css")) continue;
  const p = out + "assets/" + f;
  writeFileSync(p, readFileSync(p, "utf8").replaceAll("/classic/fonts/", "../../fonts/"));
}
const index = out + "index.html";
writeFileSync(index, readFileSync(index, "utf8")
  .replace("<title>OpenLeads</title>", "<title>OpenLeads live demo</title>\n    <meta name=\"description\" content=\"The OpenLeads app in your browser, on an invented workspace. No install.\" />"));
console.log("demo ready in site/demo");
