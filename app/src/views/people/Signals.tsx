import { RefreshCwIcon } from "lucide-react";
import { useState } from "react";

import { Body, ErrorNote, LoadingRows, Quiet } from "~/components/app/bits";
import { PageHeader } from "~/components/shell/PageHeader";
import { sectionOf } from "~/components/shell/sections";
import { Button } from "~/components/ui/button";
import { api } from "~/lib/api";
import { href, navigate } from "~/lib/router";
import { fail, toast } from "~/lib/toast";
import { useApi } from "~/lib/use-api";
import { cn } from "~/lib/utils";
import { type Signal, SignalRow } from "~/views/today/Signals";

/** The kinds, in the order they're shown, and the check that finds each one. */
const KINDS: { key: string; label: string; check?: string; how: string }[] = [
  { key: "hiring", label: "Hiring", check: "/api/signals/hiring", how: "new postings on their job boards and in Hacker News' Who is hiring" },
  { key: "launch", label: "New sites", check: "/api/signals/new-sites", how: "new names on their own domains, from the public certificate logs" },
  { key: "building", label: "New repos", check: "/api/signals/repos", how: "new public repos at the GitHub organization their homepage links to" },
  { key: "news", label: "On Hacker News", check: "/api/signals/news", how: "launches and front-page stories that link to their own site" },
  { key: "stack", label: "Stack changes", check: "/api/signals/stack", how: "tools added to or removed from their homepage" },
  { key: "opening", label: "New on the map", how: "places newly added to OpenStreetMap" },
];

interface Checked {
  checked?: number;
  signals?: number;
  limited?: boolean;
}

/** Every signal, by kind, with a way to look again now. */
export function SignalsPage({ kind }: { kind?: string }) {
  const current = KINDS.find((k) => k.key === kind);
  const res = useApi<{ signals: Signal[]; counts: Record<string, number> }>(`/api/signals?limit=200${current ? `&kind=${current.key}` : ""}`);
  const [checking, setChecking] = useState(false);
  const counts = res.data?.counts ?? {};
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const rows = res.data?.signals ?? [];
  const checks = (current ? [current] : KINDS).filter((k) => k.check);

  const check = async () => {
    setChecking(true);
    let found = 0;
    let limited = false;
    try {
      for (const k of checks) {
        const out = await api.post<Checked>(k.check!, {});
        found += out.signals ?? 0;
        limited = limited || !!out.limited;
      }
      toast(
        (found ? `${found} new ${found === 1 ? "signal" : "signals"}.` : "Nothing new since the last look.") +
          (limited ? " A free lookup limit was reached; the rest wait for the next run." : ""),
      );
      void res.reload();
    } catch (e) {
      fail(e);
    }
    setChecking(false);
  };

  const tab = (key: string, label: string, n: number) => {
    const on = (kind ?? "") === key;
    return (
      <a
        key={key || "all"}
        href={key ? href("people", "signals", key) : href("people", "signals")}
        aria-current={on ? "page" : undefined}
        className={cn(
          "inline-flex h-7 shrink-0 items-center gap-1.5 rounded-md px-2.5 text-xs text-muted-foreground transition-colors hover:text-foreground max-md:h-10 max-md:px-3 max-md:text-sm",
          on && "bg-accent font-medium text-foreground",
        )}
      >
        {label}
        <span className="text-muted-foreground tabular-nums">{n}</span>
      </a>
    );
  };

  return (
    <>
      <PageHeader
        section={sectionOf("people")}
        page="signals"
        actions={
          checks.length > 0 && (
            <Button size="sm" variant="outline" disabled={checking} onClick={check} title={`Look again now: ${checks.map((k) => k.how).join("; ")}`}>
              <RefreshCwIcon className={cn(checking && "animate-spin")} />
              {checking ? "Checking..." : "Check now"}
            </Button>
          )
        }
      />
      <Body className="gap-3">
        <nav className="max-md:tabs-fade -mx-1 flex items-center gap-0.5 overflow-x-auto px-1" aria-label="Kinds of signal">
          {tab("", "All", total)}
          {KINDS.map((k) => tab(k.key, k.label, counts[k.key] ?? 0))}
        </nav>
        {res.error && <ErrorNote message={res.error} onRetry={() => void res.reload()} />}
        <div className="overflow-hidden rounded-xl border border-border bg-card">
          {!res.data && res.loading ? (
            <LoadingRows rows={6} />
          ) : rows.length === 0 ? (
            <Quiet className="py-10">
              {current ? (
                <>
                  No {current.label.toLowerCase()} yet: {current.how}.{" "}
                  {current.check ? (
                    "Check now looks for them."
                  ) : (
                    <>
                      Try <code className="font-mono text-xs">openleads signals openings "gyms in Austin"</code>.
                    </>
                  )}
                </>
              ) : (
                <>
                  No signals yet. They come from public records about the companies in your workspace.{" "}
                  <button type="button" className="cursor-pointer underline underline-offset-2 hover:text-foreground" onClick={() => navigate("people", "companies")}>
                    Your companies
                  </button>{" "}
                  are looked at during scheduled runs, or now with Check now.
                </>
              )}
            </Quiet>
          ) : (
            rows.map((s) => <SignalRow key={s.id} s={s} onChanged={() => void res.reload()} />)
          )}
        </div>
        {current && rows.length > 0 && <p className="px-1 text-xs text-muted-foreground">From {current.how}.</p>}
      </Body>
    </>
  );
}
