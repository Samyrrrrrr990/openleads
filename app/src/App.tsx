import { useEffect, useState } from "react";

import { CommandPalette } from "~/components/shell/CommandPalette";
import { SECTIONS, sectionOf } from "~/components/shell/sections";
import { MoreSheet } from "~/components/shell/MoreSheet";
import { Sidebar } from "~/components/shell/Sidebar";
import { TabBar } from "~/components/shell/TabBar";
import { Toasts } from "~/components/shell/Toasts";
import { TooltipProvider } from "~/components/ui/tooltip";
import { api } from "~/lib/api";
import { refreshCounts } from "~/lib/counts";
import { DEMO, INSTALL, REPO } from "~/lib/demo";
import { navigate, useRoute } from "~/lib/router";
import { toggleTheme } from "~/lib/theme";
import { Approvals, Sequences, Templates } from "~/views/outreach/Outreach";
import { Warmup } from "~/views/outreach/Warmup";
import { Sites } from "~/views/sites/Sites";
import { Companies } from "~/views/people/Companies";
import { KnownPage } from "~/views/people/Known";
import { Lists } from "~/views/people/Lists";
import { People } from "~/views/people/People";
import { SignalsPage } from "~/views/people/Signals";
import { Activity, Deals, Tasks } from "~/views/pipeline/Pipeline";
import { Ask } from "~/views/ask/Ask";
import { Analytics } from "~/views/pipeline/Analytics";
import { Connections } from "~/views/settings/Connections";
import { Autopilot } from "~/views/settings/Autopilot";
import { Doctor } from "~/views/settings/Settings";
import { Embedded } from "~/views/Embedded";
import { Today } from "~/views/today/Today";
import { Workflows } from "~/views/Workflows";

function Screen() {
  const route = useRoute();
  const section = sectionOf(route.section);
  const page = route.rest[0] ?? section.pages[0]?.key;
  const arg = route.rest[1];
  // "#/<section>/classic/<path>": a classic screen under this section.
  if (route.rest[0] === "classic" && arg) return <Embedded section={section} path={arg} label={section.label} />;
  // "#/workflows/<name>" opens that workflow on the canvas.
  if (section.key === "workflows") return <Workflows open={route.rest[0]} />;
  // "#/sites/<id>" opens a site; "#/sites/new/<email>" builds one for that lead.
  if (section.key === "sites") return <Sites open={route.rest[0]} lead={route.rest[1]} />;
  switch (`${section.key}/${page ?? ""}`) {
    case "today/":
      return <Today />;
    case "ask/":
      return <Ask />;
    case "people/people":
      return <People open={arg} />;
    case "people/companies":
      return <Companies />;
    case "people/lists":
      return <Lists open={arg} person={route.rest[2]} />;
    case "people/known":
      return <KnownPage />;
    case "people/signals":
      return <SignalsPage kind={arg} />;
    case "outreach/approvals":
      return <Approvals />;
    case "outreach/sequences":
      return <Sequences />;
    case "outreach/templates":
      return <Templates />;
    case "outreach/warmup":
      return <Warmup />;
    case "pipeline/deals":
      return <Deals />;
    case "pipeline/tasks":
      return <Tasks />;
    case "pipeline/activity":
      return <Activity />;
    case "pipeline/analytics":
      return <Analytics />;
    case "settings/connections":
      return <Connections focus={arg} />;
    case "settings/model":
      return <Connections focus="model" />;
    case "settings/doctor":
      return <Doctor />;
    case "settings/autopilot":
      return <Autopilot />;
    default: {
      const p = section.pages.find((x) => x.key === page) ?? section.pages[0];
      return <Embedded section={section} page={p?.key} path={p?.classic ?? section.key} label={p?.label ?? section.label} />;
    }
  }
}

function isTyping(target: EventTarget | null): boolean {
  const el = target as HTMLElement | null;
  return !!el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.tagName === "SELECT" || el.isContentEditable);
}

/** The website's live demo says what it is, and where the real thing is. */
function DemoBar() {
  const [copied, setCopied] = useState(false);
  return (
    <div className="flex shrink-0 flex-wrap items-center justify-center gap-x-3 gap-y-1 border-b border-border bg-primary px-3 py-1.5 text-[13px] text-primary-foreground">
      <span>Live demo: invented data, running in your browser.</span>
      <button
        type="button"
        className="rounded bg-black/20 px-1.5 py-0.5 font-mono text-xs hover:bg-black/30"
        onClick={() => {
          void navigator.clipboard?.writeText(INSTALL);
          setCopied(true);
        }}
      >
        {copied ? "Copied" : INSTALL}
      </button>
      <a className="font-medium underline underline-offset-2" href={REPO} target="_blank" rel="noreferrer">
        Star it on GitHub
      </a>
    </div>
  );
}

export function App() {
  const route = useRoute();
  const [palette, setPalette] = useState(false);
  const [more, setMore] = useState(false);
  const [version, setVersion] = useState("");

  useEffect(() => {
    api
      .get<{ version: string }>("/api/state")
      .then((s) => setVersion(s.version))
      .catch(() => {});
    void refreshCounts();
  }, []);

  // Keyboard first: ⌘K opens the palette, "g" then a letter jumps, "t" flips the theme.
  useEffect(() => {
    let pendingG = 0;
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPalette((v) => !v);
        return;
      }
      if (e.metaKey || e.ctrlKey || e.altKey || isTyping(e.target)) return;
      const k = e.key.toLowerCase();
      if (pendingG && Date.now() - pendingG < 1200) {
        pendingG = 0;
        const s = SECTIONS.find((x) => x.jump === k);
        if (s) {
          e.preventDefault();
          navigate(s.key);
        }
        return;
      }
      if (k === "/") {
        // "/" goes to the ask box: the one on this screen, or the Ask tab.
        e.preventDefault();
        const box = document.querySelector<HTMLElement>("[data-ask-input]");
        if (box) box.focus();
        else navigate("ask");
        return;
      }
      if (k === "g") pendingG = Date.now();
      else if (k === "t" && e.shiftKey) toggleTheme(); // Shift+T: a bare letter is too easy to hit by accident
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // An embedded classic screen asks for the palette when you press ⌘K inside it.
  useEffect(() => {
    const onMessage = (e: MessageEvent) => {
      if (e.origin === window.location.origin && (e.data as { openleads?: string } | null)?.openleads === "palette") setPalette(true);
    };
    window.addEventListener("message", onMessage);
    return () => window.removeEventListener("message", onMessage);
  }, []);

  useEffect(() => {
    document.title = `${sectionOf(route.section).label} | OpenLeads`;
  }, [route.section]);

  return (
    <TooltipProvider delay={350}>
      <div className="flex h-full flex-col">
        {DEMO && <DemoBar />}
        <div className="flex min-h-0 flex-1">
          <Sidebar active={sectionOf(route.section).key} version={version} onOpenPalette={() => setPalette(true)} />
          <main className="flex min-w-0 flex-1 flex-col bg-background">
            <Screen />
            <TabBar active={sectionOf(route.section).key} onMore={() => setMore(true)} />
          </main>
        </div>
      </div>
      <CommandPalette open={palette} onOpenChange={setPalette} />
      <MoreSheet open={more} active={sectionOf(route.section).key} onClose={() => setMore(false)} onSearch={() => setPalette(true)} />
      <Toasts />
    </TooltipProvider>
  );
}
