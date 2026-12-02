import { ArrowRightIcon, CheckIcon, CircleCheckIcon, CircleSlashIcon, ClockIcon, ExternalLinkIcon, MessageCircleIcon, RefreshCwIcon, ShieldIcon, UserPlusIcon } from "lucide-react";
import { useState } from "react";

import { Badge } from "~/components/ui/badge";
import { Button } from "~/components/ui/button";
import { api } from "~/lib/api";
import { safeUrl } from "~/lib/format";
import { href } from "~/lib/router";
import { fail, toast } from "~/lib/toast";
import { cn } from "~/lib/utils";

/** What /api/people/get and /api/outreach-txt/check say about a company's outreach.txt. */
export interface OutreachView {
  domain: string;
  url?: string;
  found: boolean;
  policy?: "open" | "ask-first" | "no-cold-email";
  stated_policy?: string;
  contacts?: string[];
  wanted?: string[];
  unwanted?: string[];
  frequency?: string;
  agents?: string[];
  expires?: string;
  stale?: boolean;
  explain: string[];
  unreachable?: string;
  wanted_match?: string[];
  decision?: { action: "send" | "hold"; rule: string; reason: string; temporary: boolean; suggest: string };
  suggest_known?: boolean;
}

const POLICY = {
  open: { label: "Open to cold email", variant: "success" },
  "ask-first": { label: "Ask first", variant: "warning" },
  "no-cold-email": { label: "No cold email", variant: "error" },
} as const;

const PERIOD: Record<string, string> = { day: "day", week: "week", month: "month", quarter: "quarter", year: "year" };

function frequencyWords(freq: string): string {
  const [n, period] = freq.split("/");
  const count = Number(n);
  return `${count} ${count === 1 ? "email" : "emails"} per ${PERIOD[period] ?? period}, across the company`;
}

type Tone = "success" | "warning" | "error" | "info";

const TONE: Record<Tone, string> = {
  success: "bg-success/8 text-success-foreground dark:bg-success/12",
  warning: "bg-warning/8 text-warning-foreground dark:bg-warning/12",
  error: "bg-error/8 text-error-foreground dark:bg-error/12",
  info: "bg-info/8 text-info-foreground dark:bg-info/12",
};

/** The verdict for this person: will OpenLeads send, and if not, why. */
function Verdict({ o, who, isMe, action }: { o: OutreachView; who: string; isMe: boolean; action?: React.ReactNode }) {
  const d = o.decision;
  if (!d) return null;
  const rule = d.reason.replace(/^(\S+'s|the company's) outreach\.txt/, "Their outreach.txt");
  let tone: Tone = "success";
  let Icon = CircleCheckIcon;
  let head = "OpenLeads will send";
  let sub =
    isMe && o.contacts?.some((c) => c.startsWith("mailto:"))
      ? "This is the address their outreach.txt asks cold email to go to."
      : "A cold email about your pitch follows their outreach.txt.";
  if (d.rule === "warm") {
    [tone, Icon, head, sub] = ["info", MessageCircleIcon, "Their outreach.txt doesn't apply", "They've written to you, so this conversation is theirs to continue."];
  } else if (d.rule === "contact") {
    const where = d.suggest.replace(/^https:\/\//, "");
    [tone, Icon, head, sub] = ["info", ArrowRightIcon, `Write to ${where} instead`, `Their outreach.txt asks for cold email to go there, so OpenLeads won't send cold email to ${who}.`];
  } else if (d.temporary) {
    [tone, Icon, head, sub] = ["warning", ClockIcon, "Waiting on their limit", `${rule}.`];
  } else if (d.rule === "policy" && o.policy === "no-cold-email") {
    [tone, Icon, head, sub] = ["error", CircleSlashIcon, `OpenLeads won't email anyone at ${o.domain}`, "Their outreach.txt says no cold email, to any address there."];
  } else if (d.action === "hold") {
    [tone, Icon, head, sub] = ["warning", CircleSlashIcon, "OpenLeads will hold this pitch", `${rule}.`];
  }
  return (
    <div className={cn("flex items-start gap-2 rounded-lg px-3 py-2.5 text-[13px] leading-5", TONE[tone])}>
      <Icon className="mt-0.5 size-3.5 shrink-0" />
      <div className="min-w-0 flex-1">
        <div className="font-medium">{head}</div>
        <div className="opacity-90">{sub}</div>
        {action && <div className="mt-2">{action}</div>}
      </div>
    </div>
  );
}

function Line({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[6.5rem_1fr] gap-2 text-[13px] leading-5">
      <span className="text-muted-foreground">{label}</span>
      <span className="min-w-0">{children}</span>
    </div>
  );
}

/** A company's outreach.txt on the person panel: what it says, and what it means for them. */
export function OutreachTxt({
  outreach,
  email,
  name,
  domain,
  organization,
  onChanged,
}: {
  outreach: OutreachView | null | undefined;
  email: string;
  name: string;
  domain: string;
  organization: string;
  onChanged: () => Promise<unknown> | void;
}) {
  const [busy, setBusy] = useState(false);

  const check = async () => {
    setBusy(true);
    try {
      const r = await api.post<OutreachView>("/api/outreach-txt/check", { email, domain });
      if (r.unreachable) toast(`Couldn't reach ${domain} (${r.unreachable}). Nothing changed.`, "error");
      else if (!r.found) toast(`${domain} has no outreach.txt`);
      else toast(`Read ${domain}'s outreach.txt`);
      await onChanged();
    } catch (e) {
      fail(e);
    }
    setBusy(false);
  };

  const addContact = async (address: string) => {
    try {
      await api.post("/api/people/create", { email: address, organization, source: "outreach.txt" });
      toast(`Added ${address}`);
      await onChanged();
    } catch (e) {
      fail(e);
    }
  };

  if (!domain) return null;

  if (!outreach) {
    return (
      <div className="flex items-center gap-2 border-b border-border px-5 py-2.5 text-[13px] text-muted-foreground">
        <ShieldIcon className="size-3.5 shrink-0" />
        <span className="min-w-0 flex-1 truncate">No outreach.txt on file for {domain}</span>
        <Button size="xs" variant="ghost" disabled={busy} onClick={check} title={`Look for https://${domain}/.well-known/outreach.txt`}>
          <RefreshCwIcon className={cn(busy && "animate-spin")} /> Check
        </Button>
      </div>
    );
  }

  const policy = POLICY[outreach.policy ?? "open"] ?? POLICY.open;
  const matched = new Set((outreach.wanted_match ?? []).map((w) => w.toLowerCase()));
  const mailto = (outreach.contacts ?? []).filter((c) => c.startsWith("mailto:")).map((c) => c.slice(7));
  const pages = (outreach.contacts ?? []).filter((c) => c.startsWith("https://"));
  const suggest = outreach.decision?.rule === "contact" ? outreach.decision.suggest : "";
  const fileUrl = safeUrl(outreach.url ?? "");

  return (
    <section className="border-b border-border px-5 py-4" aria-label="outreach.txt">
      <div className="mb-3 flex items-center gap-2">
        <ShieldIcon className="size-3.5 text-muted-foreground" />
        <h3 className="text-xs font-medium text-muted-foreground">
          <span className="font-mono">outreach.txt</span> · {domain}
        </h3>
        <Badge variant={policy.variant} className="ms-1">
          {policy.label}
        </Badge>
        <Button size="xs" variant="ghost" className="ms-auto" disabled={busy} onClick={check} title="Fetch the file again">
          <RefreshCwIcon className={cn(busy && "animate-spin")} /> Check again
        </Button>
      </div>

      <Verdict
        o={outreach}
        who={name || "this person"}
        isMe={mailto.includes(email.toLowerCase())}
        action={
          !suggest.includes("@") ? null : outreach.suggest_known ? (
            <Button size="xs" variant="outline" className="bg-background" render={<a href={href("people", "people", suggest)} />}>
              <ArrowRightIcon /> Open {suggest}
            </Button>
          ) : (
            <Button size="xs" variant="outline" className="bg-background" onClick={() => addContact(suggest)}>
              <UserPlusIcon /> Add {suggest} as a contact
            </Button>
          )
        }
      />

      <div className="mt-3 flex flex-col gap-1.5">
        {outreach.policy === "ask-first" && (
          <Line label="Approach">One short email that asks if you may say more. No follow-ups until they reply.</Line>
        )}
        {!suggest && !mailto.includes(email.toLowerCase()) && (mailto.length > 0 || pages.length > 0) && (
          <Line label="Write to">
            {[...mailto, ...pages.map((p) => p.replace(/^https:\/\//, ""))].join(", ")}
          </Line>
        )}
        {(outreach.wanted?.length ?? 0) > 0 && (
          <Line label="Looking for">
            <span className="flex flex-wrap gap-1">
              {outreach.wanted!.map((w) => {
                const hit = matched.has(w.toLowerCase());
                return (
                  <Badge key={w} variant={hit ? "success" : "outline"} title={hit ? "Your pitch offers this" : undefined}>
                    {hit && <CheckIcon />}
                    {w}
                  </Badge>
                );
              })}
            </span>
            {outreach.stale && <span className="mt-1 block text-xs text-muted-foreground">Ignored: the file has expired.</span>}
          </Line>
        )}
        {(outreach.unwanted?.length ?? 0) > 0 && (
          <Line label="Don't pitch">
            <span className="flex flex-wrap gap-1">
              {outreach.unwanted!.map((w) => (
                <Badge key={w} variant="outline" className="text-muted-foreground">
                  {w}
                </Badge>
              ))}
            </span>
          </Line>
        )}
        {outreach.frequency && <Line label="At most">{frequencyWords(outreach.frequency)}</Line>}
        {outreach.expires && (
          <Line label={outreach.stale ? "Expired" : "Current until"}>
            <span className={cn(outreach.stale && "text-warning-foreground")}>{outreach.expires}</span>
          </Line>
        )}
      </div>

      {fileUrl && (
        <a
          className="mt-3 inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground"
          href={fileUrl}
          target="_blank"
          rel="noreferrer noopener"
        >
          Read the file <ExternalLinkIcon className="size-3" />
        </a>
      )}
    </section>
  );
}
