// The live demo on the website: the same app, answering from a recorded bundle
// (demo.json, captured from `openleads web --demo`) instead of a server. Everything in
// it is invented. Reads come from the bundle; anything that would change data or reach
// the internet says it needs the real thing. Built with VITE_OPENLEADS_DEMO=1.

export const DEMO = import.meta.env.VITE_OPENLEADS_DEMO === "1";

export const INSTALL = 'pipx install "openleads[all]"';
export const REPO = "https://github.com/Samyrrrrrr990/openleads";

export class DemoError extends Error {
  status = 403;
}

interface Replay {
  /** A request matching this pattern gets this plan... */
  match: string;
  plan: unknown;
  /** ...and running it replays these events. */
  events: unknown[];
}

interface Bundle {
  get: Record<string, unknown>;
  /** Searches the app sends as POST, keyed by path + "\u0000" + the JSON body. */
  post: Record<string, unknown>;
  replays: Replay[];
  /** "who uses linear.app": a recorded answer per site. */
  named?: Record<string, unknown>;
  /** "who do I already know": the recorded answer. */
  known?: string;
}

let bundle: Promise<Bundle> | null = null;

function load(): Promise<Bundle> {
  bundle ??= fetch("./demo.json").then((r) => r.json() as Promise<Bundle>);
  return bundle;
}

const copy = <T,>(v: T): T => JSON.parse(JSON.stringify(v)) as T;

export async function demoGet<T>(path: string, query: string): Promise<T> {
  const b = await load();
  if (path + query in b.get) return copy(b.get[path + query]) as T;
  if (path in b.get) return copy(b.get[path]) as T;
  // The same page with other filters: the closest recording of that page.
  const near = Object.keys(b.get).find((k) => k.split("?")[0] === path);
  if (near) return copy(b.get[near]) as T;
  throw new DemoError(`This part isn't in the demo. Install OpenLeads to use it: ${INSTALL}`);
}

const plans = new Map<string, Replay>();
let planCount = 0;

// "who uses linear.app", "intercom.com's customers" (openleads/cli_named.py has the full rule)
const NAMED_RE =
  /^(?:(?:find|show|list|get)\s+(?:me\s+)?)?(?:(?:who|which companies|what companies)\s+(?:uses?|is using|are using|pays? for)\s+(\S+?)|(?:who are\s+)?(\S+?)['\u2019]s?\s+(?:customers|clients))[.!?]*$/i;

const SITE_RE = /\b(?:customers?|clients?|buyers?)\b|\b[a-z0-9-]+\.(?:com|io|co|app|dev|ai|net|org|so|xyz)\b/i;

export async function demoPost<T>(path: string, body: unknown): Promise<T> {
  if (/\/(search|facets)$/.test(path)) {
    const b = await load();
    const key = path + "\u0000" + JSON.stringify(body ?? {});
    if (key in b.post) return copy(b.post[key]) as T;
    const near = Object.keys(b.post).find((k) => k.split("\u0000")[0] === path);
    if (near) return copy(b.post[near]) as T;
  }
  if (path === "/api/known/intro") {
    const b = await load();
    const key = path + "\u0000" + JSON.stringify(body ?? {});
    if (key in b.post) return copy(b.post[key]) as T;
  }
  if (path === "/api/ask/plan") {
    const text = String((body as { text?: string })?.text ?? "").trim();
    const b = await load();
    if (b.known && /\b(?:i|we)\s+(?:already\s+)?know\b/i.test(text)) return { kind: "answer", answer: b.known } as T;
    const named = NAMED_RE.exec(text);
    if (named) {
      const site = (named[1] || named[2] || "").toLowerCase().replace(/^https?:\/\/(www\.)?/, "").replace(/\/.*$/, "");
      if (b.named?.[site]) return copy(b.named[site]) as T;
      return {
        kind: "answer",
        answer:
          `The demo can't read websites from your browser. Install OpenLeads (${INSTALL}) and run ` +
          `openleads customers-of ${site || "competitor.com"}: it lists the customers that site names on its own ` +
          `pages, each with where it was found. To see a recorded one here, ask \u201cwho uses linear.app\u201d.`,
      } as T;
    }
    const hit = b.replays.find((r) => new RegExp(r.match, "i").test(text));
    if (hit) {
      const id = `demo-${++planCount}`;
      plans.set(id, hit);
      return { kind: "plan", id, plan: { ...(hit.plan as object), text }, runnable: true } as T;
    }
    if (/\b(?:like|lookalikes?|similar to)\b/i.test(text) && SITE_RE.test(text))
      return {
        kind: "answer",
        answer:
          `The demo can't read websites from your browser. Install OpenLeads (${INSTALL}) and run ` +
          `openleads lookalike yourbestcustomer.com: it reads their site, says what kind of business ` +
          `it is and where, quoting the page, and finds more like it.`,
      } as T;
    if (SITE_RE.test(text))
      return {
        kind: "answer",
        answer:
          `The demo can't read websites from your browser. Install OpenLeads (${INSTALL}) and run ` +
          `openleads customers yoursite.com: it reads your site, says who buys from you with the words ` +
          `on your page, and finds them. To see a recorded one here, ask \u201cfind customers for shopmonkey.io in Austin\u201d.`,
      } as T;
    return {
      kind: "answer",
      answer:
        `In this demo I can only replay a few requests, like “find customers for shopmonkey.io in Austin” ` +
        `or “email 20 dentists in Austin about online booking”. Install OpenLeads to ask anything: ${INSTALL}`,
    } as T;
  }
  throw new DemoError(`The demo can't change anything. Install OpenLeads to do this for real: ${INSTALL}`);
}

export async function demoStream<E>(path: string, body: unknown, onEvent: (event: E) => void) {
  const id = String((body as { id?: string })?.id ?? "");
  const hit = path === "/api/ask/run" ? plans.get(id) : undefined;
  if (!hit) throw new DemoError(`The demo can't run this. Install OpenLeads: ${INSTALL}`);
  plans.delete(id);
  for (const ev of hit.events) {
    await new Promise((r) => setTimeout(r, (ev as { type?: string }).type === "lead" ? 180 : 650));
    onEvent(copy(ev) as E);
  }
}
