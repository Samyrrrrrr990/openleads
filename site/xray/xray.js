/* openleads xray, in the browser: the software a company uses, from its public DNS.
   A port of openleads/xray.py that shares its rules (../data/saas.json);
   tests/test_site_tools.py checks that both give the same answer. The only requests are
   DNS questions to Google's public resolver, sent straight from the reader's browser. */
"use strict";
(function () {
  const TXT = 16, MX = 15, CNAME = 5, MAX_INCLUDES = 8;
  const CATEGORIES = ["AI", "Dev tools", "Work and docs", "Design", "Sales and marketing", "Support",
    "Docs and community", "Security and IT", "Money", "People", "Email and office", "Email sending",
    "Ads and search", "Research", "Shop", "Websites", "Other"];

  const cleanDomain = (text) => {
    let d = String(text || "").trim().toLowerCase().replace(/^[a-z][a-z0-9+.-]*:\/\//, "");
    d = d.split("/")[0].split("?")[0].split("#")[0].split("@").pop().split(":")[0].replace(/^\.+|\.+$/g, "");
    return d.startsWith("www.") ? d.slice(4) : d;
  };

  function fromTxt(value, rules) {
    value = value.trim().replace(/^"+|"+$/g, "").trim();
    for (const [rx, name, cat] of rules.shapes) if (new RegExp(rx, "i").test(value)) return [name, cat, true];
    const m = value.match(new RegExp(rules.plain, "i")) || value.match(new RegExp(rules.verify, "i"));
    if (!m) return null;
    const slug = m[1].toLowerCase().replace(/_/g, "-"), parts = slug.split("-");
    for (let end = parts.length; end > 0; end--) {
      const key = parts.slice(0, end).join("-");
      if (Object.hasOwn(rules.tokens, key)) return [...rules.tokens[key], true];
    }
    if (rules.skip.includes(slug) || slug.length < 4 || (slug.match(/\d/g) || []).length > 2) return ["", "", false];
    return [parts.map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" "), "Other", false];
  }

  function fromHost(name, rules) {
    const parts = name.toLowerCase().replace(/\.+$/, "").split(".");
    for (let i = 0; i < parts.length - 1; i++) {
      const key = parts.slice(i).join(".");
      if (Object.hasOwn(rules.hosts, key)) return rules.hosts[key];
    }
    return null;
  }

  const spfHosts = (v) => [...v.matchAll(/\b(?:include:|redirect=)([\w.-]+)/gi)].map((m) => m[1].replace(/\.+$/, ""));
  const data = (answer, kind) => ((answer && answer.Answer) || []).filter((a) => a.type === kind)
    .map((a) => String(a.data || "").replace(/"\s*"/g, "").replace(/^"+|"+$/g, ""));
  const flat = (s) => s.toLowerCase().replace(/[^a-z0-9]/g, "");

  async function scan(site, rules, ask) {
    const domain = cleanDomain(site), out = { domain, products: [], unread: 0 }, seen = new Set();
    const add = (name, category, record, where, known = true) => {
      if (flat(name) === flat(domain.split(".")[0]) || seen.has(name.toLowerCase())) return;
      seen.add(name.toLowerCase());
      out.products.push({ name, category, record: record.slice(0, 160), where, ...(known ? {} : { known: false }) });
    };
    if (!domain.includes(".")) return { ...out, error: `${domain} doesn't look like a domain` };
    const subs = rules.subdomains;
    const [txt, mx, dmarc, ...names] = await Promise.all([ask(domain, "TXT"), ask(domain, "MX"),
      ask(`_dmarc.${domain}`, "TXT"), ...subs.map((s) => ask(`${s}.${domain}`, "CNAME"))]);
    if (!txt && !mx) return { ...out, error: `no answer about ${domain} from the public resolver` };
    if (txt && txt.Status === 3) return { ...out, error: `${domain} isn't registered` };
    const isSpf = (v) => v.toLowerCase().startsWith("v=spf1"), spf = [];
    for (const value of data(txt, TXT)) {
      if (isSpf(value)) { spf.push(value); continue; }
      const got = fromTxt(value, rules);
      if (got && got[0]) add(got[0], got[1], value, `TXT ${domain}`, got[2]);
      else if (got) out.unread++;
    }
    for (const value of data(mx, MX)) {
      const got = fromHost(value.split(/\s+/).pop() || "", rules);
      if (got) add(got[0], got[1], `MX ${value}`, `MX ${domain}`);
    }
    const todo = spf.flatMap((v) => spfHosts(v).map((h) => [h, domain])), asked = new Set([domain]);
    while (todo.length) {
      const [h, owner] = todo.shift(), got = fromHost(h, rules);
      if (got) add(got[0], got[1], `include:${h}`, `SPF ${owner}`);
      else if (!asked.has(h) && asked.size <= MAX_INCLUDES && h.endsWith("." + domain)) {
        asked.add(h);
        for (const v of data(await ask(h, "TXT"), TXT)) if (isSpf(v)) todo.push(...spfHosts(v).map((x) => [x, h]));
      }
    }
    for (const value of data(dmarc, TXT)) {
      for (const m of value.matchAll(/mailto:[^@,;\s]+@([\w.-]+)/gi)) {
        const got = m[1].toLowerCase().endsWith(domain) ? null : fromHost(m[1], rules);
        if (got && got[1] === "Security and IT") add(got[0], got[1], value, `DMARC ${domain}`);
      }
    }
    subs.forEach((sub, i) => {
      for (const target of data(names[i], CNAME)) {
        const got = fromHost(target, rules);
        if (got) { add(got[0], got[1], `${sub}.${domain} -> ${target.replace(/\.+$/, "")}`, `CNAME ${sub}.${domain}`); break; }
      }
    });
    const at = (p) => { const i = CATEGORIES.indexOf(p.category); return i < 0 ? 99 : i; };
    const low = (p) => p.name.toLowerCase();
    out.products.sort((a, b) => at(a) - at(b) || (a.known === false) - (b.known === false)
      || (low(a) < low(b) ? -1 : low(a) > low(b) ? 1 : 0));
    return out;
  }

  if (typeof module !== "undefined") { module.exports = { scan, fromTxt, fromHost, cleanDomain }; return; }

  // --- the page ------------------------------------------------------------------------- //
  const $ = (id) => document.getElementById(id);
  const el = (tag, cls, text) => { const n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; };
  const ask = async (name, type) => {
    try {
      const r = await fetch(`https://dns.google/resolve?name=${encodeURIComponent(name)}&type=${type}`);
      return r.ok ? await r.json() : null;
    } catch { return null; }
  };
  const rules = fetch("../data/saas.json").then((r) => r.json());
  let turn = 0;

  function show(res) {
    const box = $("result");
    box.replaceChildren();
    if (res.error) { box.append(el("p", "tl-error", `${res.error[0].toUpperCase()}${res.error.slice(1)}.`)); return; }
    const n = res.products.length, head = el("div", "tl-result__head");
    head.append(el("h2", "", res.domain), el("p", "", `${n} product${n === 1 ? "" : "s"} named in its public DNS`));
    const copy = el("button", "tl-btn tl-btn--sm", "Copy link");
    copy.type = "button";
    copy.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(location.href); copy.textContent = "Copied"; } catch { copy.textContent = "Copy it from the address bar"; }
      setTimeout(() => { copy.textContent = "Copy link"; }, 1600);
    });
    head.append(copy);
    box.append(head);
    const groups = new Map();
    for (const p of res.products) groups.set(p.category, [...(groups.get(p.category) || []), p]);
    const dl = el("dl", "tl-groups");
    for (const [cat, products] of groups) {
      const dd = el("dd");
      for (const p of products) {
        const d = el("details", "tl-item"), s = el("summary", "", p.name), rec = el("div", "tl-record");
        rec.append(el("span", "", p.where), el("code", "", p.record));
        d.append(s, rec);
        dd.append(d);
      }
      dl.append(el("dt", "", cat), dd);
    }
    box.append(n ? dl : el("p", "tl-quiet", "Nothing on OpenLeads' list. Small companies often verify nothing."));
    if (res.unread) box.append(el("p", "tl-quiet", `${res.unread} more verification record${res.unread === 1 ? " doesn't" : "s don't"} say whose they are.`));
    if (n) box.append(el("p", "tl-quiet", "Open a product to see the record that names it. A record means someone there set the product up. It can outlive the contract."));
  }

  async function run(site) {
    const domain = cleanDomain(site), mine = ++turn;
    if (!domain) return;
    $("site").value = domain;
    history.replaceState(null, "", `?d=${encodeURIComponent(domain)}`);
    $("result").replaceChildren(el("p", "tl-quiet", `Asking the public resolver about ${domain}...`));
    const res = await scan(domain, await rules, ask);
    if (mine === turn) show(res);
  }

  $("form").addEventListener("submit", (e) => { e.preventDefault(); run($("site").value); });
  document.querySelectorAll("[data-try]").forEach((b) => b.addEventListener("click", () => run(b.dataset.try)));
  run(new URLSearchParams(location.search).get("d") || "stripe.com");
})();
