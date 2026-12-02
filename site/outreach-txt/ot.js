// outreach.txt in the browser: the same parser, generator and plain-English reading as
// openleads/outreach/outreach_txt.py, so this page and `openleads outreach-txt` agree.
// Nothing typed here is sent anywhere.
(() => {
  "use strict";

  const SPEC = "samyrrrrrr990.github.io/openleads/outreach-txt";
  const MAX_BYTES = 32 * 1024;
  const POLICIES = ["open", "ask-first", "no-cold-email"];
  const PERIODS = { day: 1, week: 7, month: 30, quarter: 91, year: 365 };
  const KNOWN = ["policy", "contact", "wanted", "unwanted", "frequency", "agent", "expires", "canonical"];
  const SINGLE = ["policy", "frequency", "expires"];
  const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
  const FREQ_RE = /^\s*(\d{1,4})\s*\/\s*([a-z]+)\s*$/i;
  const DAY = 86400000;

  // ---------------------------------------------------------------- parsing
  function parseWhen(value) {
    const v = (value || "").trim();
    if (!v) return null;
    if (/^\d{4}-\d{2}-\d{2}$/.test(v)) {
      const t = Date.parse(v + "T00:00:00Z");
      if (Number.isNaN(t) || new Date(t).toISOString().slice(0, 10) !== v) return null;
      return t + DAY; // valid through that whole day
    }
    if (!/^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/.test(v)) return null;
    const zoned = /(z|[+-]\d{2}:?\d{2})$/i.test(v) ? v.replace(/z$/, "Z") : v + "Z";
    const t = Date.parse(zoned.replace(" ", "T"));
    return Number.isNaN(t) ? null : t;
  }

  function parseFrequency(value) {
    const m = FREQ_RE.exec(value || "");
    if (!m) return null;
    const n = Number(m[1]);
    const period = m[2].toLowerCase().replace(/s+$/, "");
    if (n < 1 || !(period in PERIODS)) return null;
    return [n, period];
  }

  const splitTopics = (v) => v.split(",").map((t) => t.trim()).filter(Boolean);

  function contactUri(value) {
    const v = value.trim();
    const low = v.toLowerCase();
    if (low.startsWith("mailto:")) {
      let addr = v.slice(7);
      try { addr = decodeURIComponent(addr); } catch { /* keep it as written */ }
      addr = addr.split("?")[0].trim();
      return EMAIL_RE.test(addr) ? "mailto:" + addr.toLowerCase() : null;
    }
    if (low.startsWith("https://")) {
      try { return new URL(v).hostname ? v : null; } catch { return null; }
    }
    return null;
  }

  const looksLikeHtml = (text) => {
    const head = text.trimStart().slice(0, 512).toLowerCase();
    return head.startsWith("<") || head.includes("<html") || head.includes("<!doctype");
  };

  function parse(text) {
    if (!text || new TextEncoder().encode(text).length > MAX_BYTES || looksLikeHtml(text)) return null;
    const f = { policy: "", contacts: [], wanted: [], unwanted: [], frequency: null, agents: [], expires: "",
                canonical: [], errors: [], warnings: [] };
    const seen = {};
    let recognised = 0;
    text.split(/\r\n|\r|\n/).forEach((raw, i) => {
      const n = i + 1;
      const line = raw.trim().replace(/^﻿/, "");
      if (!line || line.startsWith("#")) return;
      const at = line.indexOf(":");
      if (at < 0) { f.errors.push(`line ${n}: no 'Name: value' here, so it was skipped`); return; }
      const key = line.slice(0, at).trim().toLowerCase();
      const value = line.slice(at + 1).trim();
      if (!KNOWN.includes(key)) return; // a later version's field
      recognised += 1;
      const label = key[0].toUpperCase() + key.slice(1);
      if (SINGLE.includes(key) && seen[key]) {
        f.warnings.push(`line ${n}: ${label} appears more than once; the first one counts`);
        return;
      }
      if (key === "policy") {
        const v = value.toLowerCase();
        if (POLICIES.includes(v)) { f.policy = v; seen[key] = true; }
        else f.errors.push(`line ${n}: Policy must be open, ask-first or no-cold-email`);
      } else if (key === "contact") {
        const c = contactUri(value);
        if (c) f.contacts.push(c);
        else f.errors.push(`line ${n}: Contact must be a mailto: address or an https: page`);
      } else if (key === "wanted") {
        f.wanted.push(...splitTopics(value));
      } else if (key === "unwanted") {
        f.unwanted.push(...splitTopics(value));
      } else if (key === "frequency") {
        const fr = parseFrequency(value);
        if (fr) { f.frequency = fr; seen[key] = true; }
        else f.errors.push(`line ${n}: Frequency looks like 1/quarter (day, week, month, quarter or year)`);
      } else if (key === "agent") {
        if (contactUri(value) && value.toLowerCase().startsWith("https://")) f.agents.push(value);
        else f.errors.push(`line ${n}: Agent must be an https: address`);
      } else if (key === "expires") {
        if (parseWhen(value) !== null) { f.expires = value; seen[key] = true; }
        else f.errors.push(`line ${n}: Expires must be a date like 2027-12-31`);
      } else if (key === "canonical") {
        if (value.toLowerCase().startsWith("https://")) f.canonical.push(value);
        else f.errors.push(`line ${n}: Canonical must be an https: address`);
      }
    });
    if (!recognised) return null;
    if (!f.expires) f.warnings.push("no Expires date: add one so senders know the file is current");
    return f;
  }

  // ---------------------------------------------------------------- reading
  const isStale = (f) => { const t = parseWhen(f.expires); return t !== null && t < Date.now(); };
  const mailtos = (f) => f.contacts.filter((c) => c.startsWith("mailto:")).map((c) => c.slice(7));
  const pages = (f) => f.contacts.filter((c) => c.toLowerCase().startsWith("https://"));

  function explain(f) {
    const out = [];
    const policy = f.policy || "open";
    if (policy === "no-cold-email") out.push("No cold email to anyone at this domain. OpenLeads won't send one.");
    else if (policy === "ask-first") out.push("Ask first: one short email to each person, and no follow-ups until they reply.");
    else out.push(f.policy ? "Cold email is welcome." : "No Policy line, so cold email is treated as welcome.");
    if (mailtos(f).length) out.push(`Cold email goes to ${mailtos(f).join(", ")}, not to people's own addresses.`);
    else if (pages(f).length) out.push(`Use ${pages(f)[0]} instead of email.`);
    if (f.wanted.length) out.push(isStale(f) ? "Wanted is ignored: the file has expired." : `Looking for: ${f.wanted.join(", ")}.`);
    if (f.unwanted.length) out.push(`Don't pitch: ${f.unwanted.join(", ")}.`);
    if (f.frequency) {
      const [n, period] = f.frequency;
      out.push(`At most ${n} cold ${n === 1 ? "email" : "emails"} per ${period} from one sender, across the whole domain.`);
    }
    if (f.agents.length) out.push(`An agent answers at ${f.agents[0]}.`);
    if (f.expires) out.push((isStale(f) ? "Expired on " : "Current until ") + f.expires + ".");
    return out;
  }

  // -------------------------------------------------------------- generator
  function render(fields) {
    const lines = [];
    const domain = (fields.domain || "").trim().toLowerCase();
    if (domain) lines.push(`# https://${domain}/.well-known/outreach.txt`);
    lines.push(`# Spec: ${SPEC}`);
    const policy = (fields.policy || "").trim().toLowerCase();
    if (policy) {
      if (!POLICIES.includes(policy)) throw new Error("policy must be open, ask-first or no-cold-email");
      lines.push(`Policy: ${policy}`);
    }
    for (const raw of fields.contacts || []) {
      const c = raw.trim();
      if (!c) continue;
      const uri = /^(mailto:|https:\/\/)/i.test(c) ? c : c.includes("@") ? `mailto:${c}` : c;
      const ok = contactUri(uri);
      if (!ok) throw new Error(`"${c}" isn't an email address or an https:// page`);
      lines.push(`Contact: ${ok}`);
    }
    for (const [key, label] of [["wanted", "Wanted"], ["unwanted", "Unwanted"]]) {
      const topics = splitTopics(fields[key] || "");
      if (topics.length) lines.push(`${label}: ${topics.join(", ")}`);
    }
    if (fields.frequency) {
      const fr = parseFrequency(fields.frequency);
      if (!fr) throw new Error("frequency looks like 1/quarter");
      lines.push(`Frequency: ${fr[0]}/${fr[1]}`);
    }
    let expires = (fields.expires || "").trim();
    if (!expires) expires = yearFromNow();
    if (parseWhen(expires) === null) throw new Error("the date doesn't look right");
    lines.push(`Expires: ${expires}`);
    return lines.join("\n") + "\n";
  }

  function yearFromNow() {
    const d = new Date();
    const next = new Date(Date.UTC(d.getUTCFullYear() + 1, d.getUTCMonth(), d.getUTCDate()));
    if (next.getUTCMonth() !== d.getUTCMonth()) next.setUTCDate(0); // 29 February
    return next.toISOString().slice(0, 10);
  }

  if (typeof document !== "undefined") boot();

  function boot() {
    // -------------------------------------------------------------- the page
    const $ = (sel) => document.querySelector(sel);
    const esc = (s) => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

    function highlight(text) {
      return text.split("\n").map((line) => {
        if (line.startsWith("#")) return `<span class="c">${esc(line)}</span>`;
        const at = line.indexOf(":");
        return at > 0 ? `<span class="k">${esc(line.slice(0, at + 1))}</span>${esc(line.slice(at + 1))}` : esc(line);
      }).join("\n");
    }

    function toast(message) {
      const t = $("#toast");
      if (!t) return;
      t.textContent = message;
      t.classList.add("is-on");
      clearTimeout(toast.timer);
      toast.timer = setTimeout(() => t.classList.remove("is-on"), 1800);
    }

    function cleanDomain(v) {
      return (v || "").trim().toLowerCase().replace(/^https?:\/\//, "").split("/")[0].split("@").pop().replace(/\.$/, "");
    }

    const form = $("#ot-form");
    let current = "";

    function update() {
      const data = new FormData(form);
      const policy = data.get("policy") || "open";
      const open = policy !== "no-cold-email";
      form.querySelectorAll("[data-when-open]").forEach((el) => { el.hidden = !open; });
      const domain = cleanDomain(data.get("domain"));
      const n = String(data.get("freq_n") || "").trim();
      const fields = {
        domain,
        policy,
        contacts: open ? [String(data.get("contact") || "")] : [],
        wanted: open ? String(data.get("wanted") || "") : "",
        unwanted: String(data.get("unwanted") || ""),
        frequency: open && n ? `${n}/${data.get("freq_period")}` : "",
        expires: String(data.get("expires") || ""),
      };
      const error = $("#ot-error");
      try {
        current = render(fields);
        error.hidden = true;
      } catch (e) {
        error.textContent = `Fix this to update the file: ${e.message}.`;
        error.hidden = false;
        return;
      }
      $("#ot-text").innerHTML = highlight(current);
      const host = domain || "your-domain.com";
      $("#ot-path").innerHTML = `${esc(host)}<b>/.well-known/outreach.txt</b>`;
      $("#ot-url").textContent = `https://${host}/.well-known/outreach.txt`;
      const f = parse(current);
      $("#ot-explain").innerHTML = (f ? explain(f) : []).map((l) => `<li>${esc(l)}</li>`).join("");
    }

    function check() {
      const text = $("#ot-paste").value;
      const out = $("#ot-result");
      if (!text.trim()) { out.innerHTML = '<p class="ot-quiet">Paste a file to see what senders will do with it.</p>'; return; }
      const f = parse(text);
      if (!f) {
        out.innerHTML = '<div class="ot-verdict is-bad"><i></i>Not an outreach.txt</div>' +
          '<p class="ot-quiet">No Policy, Contact, Wanted, Unwanted, Frequency, Agent, Expires or Canonical line, ' +
          "or it's HTML, or it's over 32 KiB. Senders will act as if there's no file.</p>";
        return;
      }
      const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
      const verdict = f.errors.length
        ? `<div class="ot-verdict is-bad"><i></i>${plural(f.errors.length, "problem", "problems")} to fix</div>`
        : f.warnings.length
          ? `<div class="ot-verdict is-warn"><i></i>Valid, with ${plural(f.warnings.length, "note", "notes")}</div>`
          : '<div class="ot-verdict"><i></i>Valid. Senders will follow this.</div>';
      const msgs = [...f.errors.map((m) => `<li class="is-bad">${esc(m)}</li>`), ...f.warnings.map((m) => `<li class="is-warn">${esc(m)}</li>`)];
      out.innerHTML = verdict + (msgs.length ? `<ul class="ot-msgs">${msgs.join("")}</ul>` : "") +
        `<div class="ot-reads"><h3>What a sender reads</h3><ul>${explain(f).map((l) => `<li>${esc(l)}</li>`).join("")}</ul></div>`;
    }

    function flash(btn, label) {
      const was = btn.textContent;
      btn.textContent = label;
      btn.classList.add("is-done");
      setTimeout(() => { btn.textContent = was; btn.classList.remove("is-done"); }, 1400);
    }

    if (form) {
      form.elements.expires.value = yearFromNow();
      form.addEventListener("input", update);
      form.addEventListener("change", update);
      form.addEventListener("submit", (e) => e.preventDefault());
      update();
      $("#ot-copy").addEventListener("click", async (e) => {
        try {
          await navigator.clipboard.writeText(current);
          flash(e.currentTarget, "Copied");
        } catch {
          toast("Couldn't copy. Select the text and copy it instead.");
        }
      });
      $("#ot-download").addEventListener("click", (e) => {
        const url = URL.createObjectURL(new Blob([current], { type: "text/plain;charset=utf-8" }));
        const a = Object.assign(document.createElement("a"), { href: url, download: "outreach.txt" });
        document.body.append(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        flash(e.currentTarget, "Saved");
      });
    }
    const paste = $("#ot-paste");
    if (paste) paste.addEventListener("input", check);

    const nav = $("#nav");
    const onScroll = () => nav && nav.classList.toggle("is-scrolled", window.scrollY > 4);
    window.addEventListener("scroll", onScroll, { passive: true });
    onScroll();
  }

  // For the tests in tests/test_site_outreach_txt.py (run under Node when it's there).
  if (typeof module !== "undefined") module.exports = { parse, render, explain, parseWhen };
})();
