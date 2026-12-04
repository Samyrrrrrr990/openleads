// node record.mjs <base> <out.json>: visit every screen of the app and keep each GET /api response.
import { spawn } from "node:child_process";
import { writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [base, out] = process.argv.slice(2);
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const port = 9800 + Math.floor(Math.random() * 100);
const chrome = spawn(CHROME, ["--headless=new", `--remote-debugging-port=${port}`,
  `--user-data-dir=${mkdtempSync(join(tmpdir(), "rec-"))}`, "--window-size=1280,860"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ws;
let opened;
for (let i = 0; i < 50 && !ws; i++) {
  try {
    const page = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === "page");
    if (page) { ws = new WebSocket(page.webSocketDebuggerUrl); opened = new Promise((r) => ws.addEventListener("open", r, { once: true })); break; }
  } catch {}
  await sleep(200);
}
await opened;
let id = 0;
const pending = new Map();
const reqs = new Map();          // requestId -> url (GET /api only)
const got = {};
ws.addEventListener("message", async (e) => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); return; }
  if (m.method === "Network.requestWillBeSent") {
    const u = new URL(m.params.request.url);
    if (u.pathname.startsWith("/api/") && m.params.request.method === "GET") reqs.set(m.params.requestId, u.pathname + u.search);
    if (/\/api\/.*\/(search|facets)$/.test(u.pathname) && m.params.request.method === "POST")
      reqs.set(m.params.requestId, u.pathname + "\u0000" + (m.params.request.postData || "{}"));
  }
  if (m.method === "Network.loadingFinished" && reqs.has(m.params.requestId)) {
    const key = reqs.get(m.params.requestId);
    const r = await send("Network.getResponseBody", { requestId: m.params.requestId });
    try { got[key] = JSON.parse(r.result.body); } catch { console.error("not json", key); }
  }
});
const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); setTimeout(() => { if (pending.has(i)) { pending.delete(i); r({}); } }, 8000); });
const save = () => writeFileSync(out, JSON.stringify(got));
const evaluate = async (expr) => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;

await send("Network.enable");
await send("Page.enable");
await send("Page.navigate", { url: base + "/#/today" });
await sleep(3000);
const routes = ["today", "ask", "people", "people/companies", "people/lists", "people/signals",
  "outreach", "outreach/approvals", "outreach/sequences", "outreach/templates", "outreach/warmup",
  "workflows", "pipeline", "pipeline/deals", "pipeline/tasks", "pipeline/activity",
  "pipeline/analytics", "settings", "settings/connections", "settings/doctor", "settings/autopilot", "sites"];
for (const r of routes) {
  console.log("route", r);
  await evaluate(`location.hash = "#/${r}"`);
  await sleep(1800);
  save();
}
// Open a few records: people, companies, lists, sequences, workflows.
for (const [route, pattern] of [["people", "#/people/[^/]*%40|#/people/[^/]*@"], ["people/companies", "#/people/companies/."],
  ["people/lists", "#/people/lists/."], ["outreach/sequences", "#/outreach/sequences/."], ["workflows", "#/workflows/."]]) {
  await evaluate(`location.hash = "#/${route}"`);
  await sleep(1500);
  const links = await evaluate(`[...new Set([...document.querySelectorAll("a[href]")].map(a => a.getAttribute("href")).filter(h => new RegExp(${JSON.stringify(pattern)}).test(h)))].slice(0, 4)`);
  console.log("links", route, JSON.stringify(links));
  for (const h of links || []) {
    await evaluate(`location.hash = ${JSON.stringify(h)}`);
    await sleep(1500);
  }
  // Rows that open on click (no link): click the first few table rows.
  if (!links?.length) {
    for (let i = 0; i < 3; i++) {
      await evaluate(`location.hash = "#/${route}"`);
      await sleep(1200);
      await evaluate(`(() => { const rows = document.querySelectorAll("tbody tr, [role=row], li button"); rows[${i}]?.click(); })()`);
      await sleep(1500);
    }
  }
}
writeFileSync(out, JSON.stringify(got));
console.log(Object.keys(got).length, "responses");
console.log(Object.keys(got).sort().join("\n"));
ws.close();
chrome.kill();
