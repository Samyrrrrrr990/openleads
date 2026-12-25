/* openleads unmask, in the browser: which tool sent a cold email, what it tracks, how to get out.
   A port of openleads/unmask.py that shares its rules (../data/senders.json);
   tests/test_site_tools.py checks that both give the same answer. The email is read on this
   page and never uploaded. With "look up" on, the page asks Google's public resolver and
   rdap.org about the domains in it, never about you. */
"use strict";
(function () {
  const ORDER = ["sales", "crm", "tracker", "newsletter", "delivery"];
  const KINDS = { sales: "cold email tool", crm: "CRM", tracker: "open and click tracker",
    newsletter: "newsletter tool", delivery: "delivery service" };
  const LINK = /<a\b[^>]*?\bhref\s*=\s*(?:"([^"]*)"|'([^']*)')[^>]*>(.*?)<\/a\s*>/gis;
  const IMG = /<img\b[^>]*>/gi, TAG = /<[^>]+>/g, URLS = /https?:\/\/[^\s<>"')\]]+/gi;
  const HIDDEN = /display\s*:\s*none|visibility\s*:\s*hidden|(?:^|[;\s"'])(?:width|height)\s*:\s*[01](?:px)?\s*(?:;|$|!)/i;
  const DOMAIN = /\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,}\b/gi;
  const MERGE = /\{\{\s*[A-Za-z_][\w .|]{0,40}\}\}|\{(?:first|last|company|full)[ _]?name\}|\[(?:first|last|company)[ _]?name\]|%(?:first|last|company)_?name%/i;
  const REPLY = /^\s*(?:re|fwd?|aw|sv)\s*:/i;
  const UNSUB = /unsubscribe|opt[ -]?out|stop (?:receiving|emailing)|remove (?:me|yourself)|not interested/i;
  const ZW = /([A-Za-z])[\u200b\u200c\u200d\u2060\ufeff]+(?=[A-Za-z])/g;
  const TWO_PART = new Set(["co", "com", "org", "net", "ac", "gov", "edu"]);
  const NAMED = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: "\u00a0", zwnj: "\u200c", zwj: "\u200d",
    ndash: "\u2013", mdash: "\u2014", lsquo: "\u2018", rsquo: "\u2019", ldquo: "\u201c", rdquo: "\u201d", hellip: "\u2026", copy: "\u00a9", shy: "\u00ad" };

  // --- reading a message ---------------------------------------------------------------- //
  const unescape = (s) => s.replace(/&(?:#x([0-9a-f]{1,6})|#(\d{1,7})|([a-z]+));?/gi, (all, hex, dec, name) => {
    if (name) return Object.hasOwn(NAMED, name.toLowerCase()) ? NAMED[name.toLowerCase()] : all;
    const n = hex ? parseInt(hex, 16) : parseInt(dec, 10);
    return n > 0 && n <= 0x10ffff ? String.fromCodePoint(n) : all;
  });
  const bytes = (bin) => Uint8Array.from(bin, (c) => c.charCodeAt(0) & 255);
  const decode = (bin, charset) => {
    try { return new TextDecoder(charset || "utf-8").decode(bytes(bin)); } catch { return new TextDecoder().decode(bytes(bin)); }
  };
  const fromBase64 = (s) => { try { return atob(s.replace(/[^A-Za-z0-9+/]/g, "").replace(/^((?:.{4})*).$/, "$1")); } catch { return ""; } };
  const fromQp = (s) => s.replace(/[ \t]*=\r?\n/g, "").replace(/=([0-9a-f]{2})/gi, (_, h) => String.fromCharCode(parseInt(h, 16)));
  const squash = (s) => s.split(/\s+/).filter(Boolean).join(" ");
  const words = (value) => squash(String(value || "").replace(/(=\?[^?]+\?[bq]\?[^?]*\?=)\s+(?==\?)/gi, "$1").replace(
    /=\?([^?*]+)(?:\*[^?]*)?\?([bq])\?([^?]*)\?=/gi, (_, cs, enc, text) =>
      decode(enc.toLowerCase() === "b" ? fromBase64(text) : fromQp(text.replace(/_/g, " ")), cs)));

  function parse(bin) {
    const cut = bin.match(/\r?\n\r?\n/), head = cut ? bin.slice(0, cut.index) : bin;
    const headers = [];
    for (const line of head.split(/\r?\n/)) {
      if (/^[ \t]/.test(line) && headers.length) headers[headers.length - 1][1] += "\n" + line;
      else { const m = line.match(/^([^\s:]+):[ \t]?(.*)$/); if (m) headers.push([m[1].toLowerCase(), m[2]]); }
    }
    const all = (name) => headers.filter((h) => h[0] === name.toLowerCase()).map((h) => decode(h[1]));
    return { all, get: (name) => { const v = all(name); return v.length ? v[0] : null; }, body: cut ? bin.slice(cut.index + cut[0].length) : "" };
  }
  const param = (value, name) => {
    const m = String(value || "").match(new RegExp(`;\\s*${name}\\*?\\s*=\\s*(?:"([^"]*)"|([^;\\s]+))`, "i"));
    return m ? m[1] ?? m[2] : "";
  };

  function bodies(msg, depth = 0) {
    const type = msg.get("Content-Type") || "text/plain", kind = type.split(";")[0].trim().toLowerCase();
    const out = { html: "", text: "" };
    if (depth > 12) return out;
    const into = (part) => { const b = bodies(part, depth + 1); out.html += b.html; out.text += b.text; };
    const edge = param(type, "boundary");
    if (kind.startsWith("multipart/") && edge) {
      const parts = ("\n" + msg.body).split(new RegExp(`\\r?\\n--${edge.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?=--|[ \\t]*\\r?\\n)`));
      for (const p of parts.slice(1)) { if (p.startsWith("--")) break; into(parse(p.replace(/^[ \t]*\r?\n/, ""))); }
      return out;
    }
    if (kind === "message/rfc822") { into(parse(msg.body)); return out; }
    if ((kind !== "text/html" && kind !== "text/plain") || param(msg.get("Content-Disposition"), "filename") || param(type, "name")) return out;
    const how = (msg.get("Content-Transfer-Encoding") || "").trim().toLowerCase();
    const raw = how === "base64" ? fromBase64(msg.body) : how === "quoted-printable" ? fromQp(msg.body) : msg.body;
    out[kind === "text/html" ? "html" : "text"] = decode(raw, param(type, "charset"));
    return out;
  }

  // --- small parsers ---------------------------------------------------------------------- //
  const host = (url) => { try { return new URL(url.trim()).hostname.toLowerCase().replace(/\.+$/, ""); } catch { return ""; } };
  const root = (name) => {
    const p = String(name || "").toLowerCase().replace(/^\.+|\.+$/g, "").split(".");
    return p.slice(p.length > 2 && p[p.length - 1].length === 2 && TWO_PART.has(p[p.length - 2]) ? -3 : -2).join(".");
  };
  const on = (name, domains) => (domains || []).some((d) => name === d || name.endsWith("." + d));
  const attr = (tag, name) => {
    const m = tag.match(new RegExp(`\\b${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)'|([^\\s>]+))`, "i"));
    return m ? unescape(m[1] ?? m[2] ?? m[3] ?? "") : "";
  };
  const address = (value) => {
    const raw = squash(String(value || ""));
    const m = raw.match(/<\s*([^<>\s]+@[^<>\s]+)\s*>\s*$/) || words(raw).match(/<\s*([^<>\s]+@[^<>\s]+)\s*>/);
    if (m) return [words(m.input.slice(0, m.index)).trim().replace(/^"+|"+$/g, "").replace(/\\(.)/g, "$1").trim(), m[1]];
    const c = raw.match(/^([^\s(]+)\s*(?:\((.*)\))?/);
    return c ? [words(c[2] || ""), c[1]] : ["", ""];
  };
  const isPixel = (tag) => ["width", "height"].some((a) => ["0", "1"].includes(attr(tag, a).trim().toLowerCase().replace("px", "")))
    || HIDDEN.test(attr(tag, "style"));
  const rootHost = (v) => { const m = String(v || "").match(/@([\w.-]+)/); return m ? m[1].toLowerCase().replace(/\.+$/, "") : ""; };
  const lookalike = (domain, others) => {
    const plain = (d) => d.split(".")[0].replace(/[^a-z0-9]/g, ""), stem = plain(domain);
    return others.find((o) => o !== domain && plain(o).length >= 4 && stem.includes(plain(o))) || "";
  };

  // --- the report ----------------------------------------------------------------------------- //
  function add(rep, rule, why) {
    if (rep.tools.every((t) => t.name !== rule.name)) rep.tools.push({ name: rule.name, kind: rule.kind, why, sure: rule.sure !== false, source: rule.source || "" });
  }
  const sortTools = (rep) => rep.tools.sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind));

  function read(bin, rules) {
    const msg = parse(bin.replace(/^\s+/, ""));
    const rep = { sender: "", sender_name: "", domain: "", subject: "", tools: [], pixels: [], tracked_links: 0, links: 0,
      through: [], tells: [], unsubscribe: "", unsubscribe_to: "", auth: {}, registered: "", hosts: [], error: "" };
    const [name, addr] = address(msg.get("From"));
    if (!addr.includes("@")) {
      rep.error = "This doesn't look like a whole email. In Gmail open the message, then the three dots, then Show original or Download message. In Outlook, Save as. In Apple Mail: File, Save As, Raw Message Source.";
      return rep;
    }
    rep.sender = addr.toLowerCase(); rep.sender_name = name; rep.domain = root(addr.split("@").pop());
    rep.subject = words(msg.get("Subject"));
    const { html, text } = bodies(msg);
    const seen = squash(unescape(html.replace(/<(style|script)\b.*?<\/\1\s*>/gis, " ").replace(TAG, " "))) || squash(text);
    const ruleFor = (url) => {
      const h = host(url);
      for (const r of rules.tools) if ((h && on(h, r.hosts)) || (r.paths || []).some((p) => new RegExp(p, "i").test(url))) return [r, h];
      return [null, ""];
    };
    let links = [...html.matchAll(LINK)].map((m) => [unescape(m[1] || m[2] || ""), m[3].replace(TAG, " ")]);
    if (!html) links = (text.match(URLS) || []).map((u) => [u, u]);
    links = links.filter(([u]) => /^https?:\/\//i.test(u));
    rep.links = links.length;
    for (const [url, label] of links) {
      const [rule, clue] = ruleFor(url), shown = unescape(label).match(new RegExp(DOMAIN.source, "i"));
      const detour = shown && root(shown[0]) !== root(host(url)) && !label.includes("@");
      if (rule) add(rep, rule, `its links go through ${clue}`);
      if (rule || detour) { rep.tracked_links++; if (!rep.through.includes(host(url))) rep.through.push(host(url)); }
    }
    const images = (html.match(IMG) || []).map((t) => [t, attr(t, "src")]).filter(([, s]) => /^https?:\/\//i.test(s));
    for (const [tag, src] of images) {
      const [rule, clue] = ruleFor(src);
      if (rule) add(rep, rule, `it loads an image from ${clue}`);
      if (on(host(src), ["googleusercontent.com"])) continue;
      if ((rule || isPixel(tag)) && !rep.pixels.includes(host(src))) rep.pixels.push(host(src));
    }
    const feedback = squash(msg.get("Feedback-ID") || "");
    const carriers = [["Message-ID", rootHost(msg.get("Message-ID"))], ["Return-Path", rootHost(msg.get("Return-Path"))]];
    for (const h of msg.all("DKIM-Signature")) for (const m of h.matchAll(/\bd\s*=\s*([\w.-]+)/g)) carriers.push(["DKIM signature", m[1].toLowerCase()]);
    for (const rule of rules.tools) {
      const head = (rule.headers || []).find((h) => msg.get(h) !== null);
      if (head) add(rep, rule, `it carries the header ${head}`);
      else if (rule.feedback && new RegExp(rule.feedback, "i").test(feedback)) add(rep, rule, "its Feedback-ID header says so");
      else {
        const hit = carriers.find(([, d]) => d && on(d, rule.infra) && !on(rep.domain, rule.infra));
        if (hit) add(rep, rule, `its ${hit[0]} is on ${hit[1]}`);
      }
    }
    sortTools(rep);
    if (REPLY.test(rep.subject) && !msg.get("In-Reply-To") && !msg.get("References")) rep.tells.push(`The subject starts with "${rep.subject.split(":")[0].trim()}:", but it isn't a reply to anything.`);
    const left = rep.subject.match(MERGE) || seen.match(MERGE);
    if (left) rep.tells.push(`A template field was left unfilled: ${left[0]}`);
    const hidden = ((html || text).match(ZW) || []).length;
    if (hidden) rep.tells.push(`${hidden} invisible character${hidden > 1 ? "s" : ""} inside words, a trick to make each copy look different to spam filters.`);
    const back = address(msg.get("Reply-To"))[1];
    if (back.includes("@") && root(back.split("@").pop()) !== rep.domain) rep.tells.push(`Replies go to a different domain: ${root(back.split("@").pop())}`);
    const twin = lookalike(rep.domain, [...links.map(([u]) => root(host(u))), ...(seen.match(DOMAIN) || []).map(root)]);
    if (twin) rep.tells.push(`Sent from ${rep.domain}, not ${twin}. Cold senders use a second domain so complaints don't hurt the real one.`);
    const header = squash(msg.get("List-Unsubscribe") || "");
    if (header) {
      rep.unsubscribe = msg.get("List-Unsubscribe-Post") ? "one-click" : "header";
      const to = [...header.matchAll(/<([^>]+)>/g)].map((m) => m[1]);
      rep.unsubscribe_to = to.find((t) => t.toLowerCase().startsWith("mailto:")) || to[0] || "";
    } else if (UNSUB.test(seen)) rep.unsubscribe = "in the text";
    const results = msg.all("Authentication-Results").join(" ");
    for (const k of ["spf", "dkim", "dmarc"]) { const m = results.match(new RegExp(`\\b${k}=(\\w+)`, "i")); if (m) rep.auth[k] = m[1].toLowerCase(); }
    const urls = (links.length || html ? [...html.matchAll(LINK)].map((m) => unescape(m[1] || m[2] || "")) : []).concat(html ? [] : text.match(URLS) || [], images.map(([, s]) => s));
    rep.hosts = [...new Set(urls.filter((u) => /^http/i.test(u)).map(host))].filter((h) => h.split(".").length > 2);
    return rep;
  }

  async function lookUp(rep, rules, get, now = new Date()) {
    const hosts = rep.hosts.slice(0, 12);
    const [rdap, ...dns] = await Promise.all([get(`https://rdap.org/domain/${encodeURIComponent(rep.domain)}`),
      ...hosts.map((h) => get(`https://dns.google/resolve?name=${encodeURIComponent(h)}&type=CNAME`))]);
    hosts.forEach((h, i) => {
      const targets = ((dns[i] && dns[i].Answer) || []).filter((a) => a.type === 5).map((a) => String(a.data).replace(/\.+$/, "").toLowerCase());
      for (const rule of rules.tools) {
        const hit = targets.find((t) => on(t, rule.infra) || on(t, rule.hosts));
        if (hit) add(rep, rule, `${h} is a cover for ${hit} (public DNS)`);
      }
    });
    const born = (((rdap && rdap.events) || []).find((e) => e.eventAction === "registration") || {}).eventDate || "";
    if (/^\d{4}-\d\d-\d\d/.test(born)) {
      rep.registered = born.slice(0, 10);
      const age = Math.floor((Date.parse(now.toISOString().slice(0, 10)) - Date.parse(rep.registered)) / 864e5);
      if (age >= 0 && age < 180) rep.tells.push(`${rep.domain} was registered ${age} days ago.`);
    }
    sortTools(rep);
    return rep;
  }

  if (typeof module !== "undefined") { module.exports = { read, lookUp, root, words }; return; }

  // --- the page ----------------------------------------------------------------------------------- //
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const rules = fetch("../data/senders.json").then((r) => r.json());
  const get = async (url) => { try { const r = await fetch(url); return r.ok ? await r.json() : null; } catch { return null; } };
  const toBin = (buf) => { const b = new Uint8Array(buf); let s = ""; for (let i = 0; i < b.length; i += 8192) s += String.fromCharCode(...b.subarray(i, i + 8192)); return s; };
  const SAMPLE = `From: "Jordan Reyes" <jordan@getharborline.example>
To: you@yourcompany.example
Subject: Re: quick question, {{first_name}}
Message-ID: <CAJ1x@mail.gmail.com>
Content-Type: text/html; charset=utf-8

<p>Hi there, loved what you're building. Worth 15 minutes on how
<a href="https://x.gmtrack.net/c/abc?u=1">harborline.example</a> cuts invoice time in half?</p>
<img src="https://x.gmtrack.net/o/abc.gif" width="1" height="1">`;
  let turn = 0;

  function row(dl, title, lines) {
    const dd = el("dd");
    for (const line of [].concat(lines)) dd.append(typeof line === "string" ? el("p", "", line) : line);
    dl.append(el("dt", "", title), dd);
  }
  const linked = (url, text) => { const a = el("a", "", text); a.href = url; a.rel = "noopener"; a.target = "_blank"; return a; };

  function show(rep, data) {
    const box = $("result");
    box.replaceChildren();
    if (rep.error) { box.append(el("p", "tl-error", rep.error)); return; }
    const head = el("div", "tl-result__head");
    const top = rep.tools[0];
    head.append(el("h2", "", top ? `${top.sure ? "" : "Probably "}${top.name}` : "No known tool"),
      el("p", "", top ? `${KINDS[top.kind]}: ${top.why}` : "Nothing in this email matches a sending tool on the list."));
    box.append(head);
    const dl = el("dl", "tl-groups tl-groups--text");
    row(dl, "From", `${rep.sender_name ? rep.sender_name + ", " : ""}${rep.sender}`);
    if (rep.tools.length > 1) row(dl, "Also", rep.tools.slice(1).map((t) => `${t.name}, ${KINDS[t.kind]}: ${t.why}`));
    const track = [];
    if (rep.pixels.length) track.push(`Tells them when you open it: a hidden image on ${rep.pixels.join(", ")}`);
    if (rep.tracked_links) track.push(`${rep.tracked_links} of ${rep.links} link${rep.links === 1 ? " goes" : "s go"} through ${rep.through.join(", ")} first`);
    row(dl, "Tracking", track.length ? track : "None found.");
    if (rep.tells.length) row(dl, "Tells", rep.tells);
    if (rep.registered) row(dl, "Domain age", `${rep.domain} was registered on ${rep.registered}`);
    const out = { "one-click": "It has a one-click unsubscribe. Your mail app's own button is the safe way to use it.",
      header: "It names an address for unsubscribing. Your mail app's own button is the safe way to use it.",
      "in the text": "It mentions opting out in the text." }[rep.unsubscribe] || "It gives no way to unsubscribe.";
    const more = el("p", "", "The email can't prove which database had you. These hold work addresses and take removals: ");
    data.brokers.forEach((b, i) => { if (i) more.append(", "); more.append(linked(b.remove || b.url, b.name)); });
    row(dl, "Get out", [el("p", "", out), more]);
    box.append(dl);
  }

  async function run(bin) {
    const mine = ++turn, data = await rules, rep = read(bin, data);
    show(rep, data);
    if (rep.error || !$("online").checked) return;
    await lookUp(rep, data, get);
    if (mine === turn) show(rep, data);
  }
  const typed = () => { const v = $("source").value; if (v.trim()) run(toBin(new TextEncoder().encode(v).buffer)); };
  const file = async (f) => { if (f) { $("source").value = ""; run(toBin(await f.arrayBuffer())); $("result").scrollIntoView({ block: "nearest" }); } };
  $("form").addEventListener("submit", (e) => { e.preventDefault(); typed(); });
  $("file").addEventListener("change", (e) => file(e.target.files[0]));
  const sample = () => { $("source").value = SAMPLE; typed(); };
  $("sample").addEventListener("click", sample);
  if (new URLSearchParams(location.search).has("sample")) sample();
  const drop = $("form");
  ["dragover", "drop"].forEach((t) => drop.addEventListener(t, (e) => { e.preventDefault(); drop.classList.toggle("is-over", t === "dragover"); if (t === "drop") file(e.dataTransfer.files[0]); }));
  drop.addEventListener("dragleave", () => drop.classList.remove("is-over"));
})();
