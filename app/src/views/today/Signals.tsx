import { ArrowUpRightIcon, BriefcaseIcon, CheckIcon, GitBranchIcon, GlobeIcon, LayersIcon, MapPinIcon, NewspaperIcon, PenLineIcon } from "lucide-react";
import { useEffect, useState } from "react";

import { Panel, Row } from "~/components/app/bits";
import { Button } from "~/components/ui/button";
import { api } from "~/lib/api";
import { setCounts } from "~/lib/counts";
import { ago } from "~/lib/format";
import { classic, href } from "~/lib/router";
import { fail, toast } from "~/lib/toast";
import type { Counts } from "~/lib/types";
import { useApi } from "~/lib/use-api";

import { notifyChanged } from "./useAsk";

export interface Signal {
  id: number;
  kind: "stack" | "opening" | "hiring" | "launch" | "building" | "news" | string;
  domain: string;
  name: string;
  title: string;
  evidence: string;
  ts: number;
  seen: boolean;
  label: string;
  detail: { address?: string; added?: string; count?: number; board_url?: string };
  drafts_waiting?: number;
}

interface Drafted {
  queued: { id: number; email: string; name: string }[];
  already: number;
  nobody: boolean;
  message: string;
  counts?: Counts;
}

/** Email the people saved at a signal's company. The drafts wait in Today; nothing sends. */
function DraftButton({ s, onDone }: { s: Signal; onDone: () => void }) {
  const [busy, setBusy] = useState(false);
  if (s.drafts_waiting) {
    return (
      <span className="inline-flex items-center gap-1 text-xs text-muted-foreground max-md:text-sm" title="These emails wait for your approval in Today">
        <CheckIcon className="size-3" />
        {s.drafts_waiting === 1 ? "1 waiting" : `${s.drafts_waiting} waiting`}
      </span>
    );
  }
  const draft = async () => {
    setBusy(true);
    try {
      const res = await api.post<Drafted>("/api/signals/draft", { id: s.id });
      if (res.counts) setCounts(res.counts);
      toast(res.message);
      onDone();
      if (res.queued.length) notifyChanged();
    } catch (e) {
      fail(e);
    }
    setBusy(false);
  };
  return (
    <Button
      size="xs"
      variant="outline"
      disabled={busy}
      onClick={draft}
      className="max-md:h-9 max-md:px-3 max-md:text-sm"
      title={`Write emails to the people you've saved at ${s.name || s.domain}. They wait for your approval.`}
    >
      <PenLineIcon />
      {busy ? "Writing..." : "Draft emails"}
    </Button>
  );
}

export const ICON = { opening: MapPinIcon, hiring: BriefcaseIcon, launch: GlobeIcon, building: GitBranchIcon, news: NewspaperIcon } as Record<string, typeof LayersIcon>;

/** One signal: what changed, at which company, when, and what you can do about it. */
export function SignalRow({ s, onChanged }: { s: Signal; onChanged: () => void }) {
  const Icon = ICON[s.kind] ?? LayersIcon;
  const who = s.kind === "opening" ? s.detail.address || s.label : s.name;
  const roles = s.kind === "hiring" && s.detail.count ? ` · ${s.detail.count === 1 ? "1 new role" : `${s.detail.count} new roles`}` : "";
  const drafts = s.kind !== "opening" && !!s.domain;
  return (
    <Row className="items-start">
      <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-md border border-border bg-muted/40 text-muted-foreground">
        <Icon className="size-3.5" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[13px] leading-5 font-medium">{s.title}</p>
        <p className="truncate text-xs text-muted-foreground">
          {s.kind !== "opening" && s.domain ? (
            <a className="hover:text-foreground hover:underline" href={classic("people", `companies/${encodeURIComponent(s.domain)}`)}>
              {who}
            </a>
          ) : (
            who
          )}
          {roles}
          {" · "}
          {ago(s.ts)}
        </p>
        {(drafts || s.evidence) && (
          <div className="mt-2 flex items-center gap-3">
            {drafts && <DraftButton s={s} onDone={onChanged} />}
            {s.evidence && (
              <a
                className="inline-flex items-center gap-0.5 text-xs text-muted-foreground hover:text-foreground max-md:text-sm"
                href={s.evidence}
                target="_blank"
                rel="noreferrer noopener"
                aria-label={`Where this came from: ${s.evidence}`}
              >
                Source
                <ArrowUpRightIcon className="size-3" />
              </a>
            )}
          </div>
        )}
      </div>
    </Row>
  );
}

/** What changed lately (a company's tools, job board, new sites or repos, Hacker News, a place new on the map), each with its source. */
export function Signals() {
  const res = useApi<{ signals: Signal[]; unseen: number }>("/api/signals?limit=5");
  const rows = res.data?.signals ?? [];
  const unseen = res.data?.unseen ?? 0;
  // The count shows what's new since the last visit, like "Added since your last visit".
  useEffect(() => {
    if (unseen) void api.post("/api/signals/seen").catch(() => {});
  }, [unseen]);
  if (!rows.length) return null;
  return (
    <Panel
      title="Signals"
      count={unseen || undefined}
      action={
        <a className="text-xs text-muted-foreground hover:text-foreground" href={href("people", "signals")}>
          See all
        </a>
      }
    >
      {rows.map((s) => (
        <SignalRow key={s.id} s={s} onChanged={() => void res.reload()} />
      ))}
    </Panel>
  );
}
