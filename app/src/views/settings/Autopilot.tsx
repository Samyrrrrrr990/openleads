import { useState } from "react";
import {
  BanIcon,
  BotIcon,
  CalendarClockIcon,
  CircleAlertIcon,
  GaugeIcon,
  KeyRoundIcon,
  ScaleIcon,
  MessageSquareWarningIcon,
  ShieldCheckIcon,
  UserIcon,
  UsersRoundIcon,
  WorkflowIcon,
  type LucideIcon,
} from "lucide-react";

import { Body, ErrorNote, LoadingRows, Panel, Quiet, Row } from "~/components/app/bits";
import { PageHeader } from "~/components/shell/PageHeader";
import { sectionOf } from "~/components/shell/sections";
import { Badge } from "~/components/ui/badge";
import { Button } from "~/components/ui/button";
import { Spinner } from "~/components/ui/spinner";
import { api } from "~/lib/api";
import { ago, plural } from "~/lib/format";
import { fail, toast } from "~/lib/toast";
import { useApi } from "~/lib/use-api";
import { cn } from "~/lib/utils";

const SECTION = sectionOf("settings");

interface Rules {
  emails_per_day: number | null;
  fit_grade_at_least: string;
  countries: string[];
  never_say: string[];
  replies_mentioning: string[];
  agents?: Record<string, string[]>;
}

interface Entry {
  id: number;
  ts: number;
  actor: string;
  action: string;
  summary: string;
  detail: { email?: string; tool?: string; subject?: string; erased?: boolean };
}

/** A tool call the constitution's [agents] section didn't allow. */
const refused = (e: Entry) => e.action === "tool" && e.summary.includes("(refused");

/** What happened, past the status word: the reason for a hold, the subject of a send. */
function said(e: Entry): string {
  if (e.action === "send") return e.detail.subject ? `"${e.detail.subject}"` : "";
  if (e.action === "tool") return refused(e) ? `${e.detail.tool ?? ""}, not allowed by [agents]` : (e.detail.tool ?? e.summary);
  return e.summary.replace(/^(?:held|skipped|failed)(?::\s*)?/i, "");
}

interface Status {
  file: string;
  in_force: boolean;
  error?: string;
  rules: Partial<Rules>;
  plain: string[];
  sent_today: number;
  budget_left_today: number | null;
  ledger: { ok: boolean; entries: number; erased: number; head: string; problem?: string; at?: number };
  entries: Entry[];
  autonomy?: Autonomy;
}

interface Autonomy {
  level: "propose" | "send";
  since?: number | null;
  record?: { sends: number; bounced: number; complaints: number };
  earn_after?: { sends: number; bounce_rate_below: number; complaints: number };
  lose_on?: { complaints: number };
  plain: string;
}

const pct = (x: number) => `${Math.round(x * 1000) / 10}%`;

/** Who asked, as a small mark: you, an AI agent, a schedule or a workflow. */
const ACTORS: Record<string, { icon: LucideIcon; word: string }> = {
  you: { icon: UserIcon, word: "You" },
  agent: { icon: BotIcon, word: "AI agent" },
  schedule: { icon: CalendarClockIcon, word: "Schedule" },
  workflow: { icon: WorkflowIcon, word: "Workflow" },
  constitution: { icon: ScaleIcon, word: "Constitution" },
};

const ACTION_WORD: Record<string, string> = {
  send: "Sent",
  hold: "Held",
  error: "Failed",
  tool: "Tool",
  constitution: "Rules",
  erase: "Erased",
  autonomy: "Autonomy",
  complaint: "Complaint",
};

function Chips({ items, inline }: { items: string[]; inline?: boolean }) {
  return (
    <span className={cn("flex flex-wrap gap-1", !inline && "mt-1")}>
      {items.map((x) => (
        <span key={x} className="rounded-md border border-border bg-muted/40 px-1.5 py-px font-mono text-[11.5px] text-foreground">
          {x}
        </span>
      ))}
    </span>
  );
}

function RuleRow({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children?: React.ReactNode }) {
  return (
    <Row>
      <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-md border border-border bg-muted/40 text-muted-foreground">
        <Icon className="size-3.5" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[13px] leading-5 font-medium">{title}</p>
        {children && <div className="text-xs leading-5 text-muted-foreground">{children}</div>}
      </div>
    </Row>
  );
}

function RulesPanel({ s }: { s: Status }) {
  const r = s.rules;
  const budget = r.emails_per_day;
  const used = budget ? Math.min(100, (s.sent_today / budget) * 100) : 0;
  const rows: React.ReactNode[] = [];
  if (budget !== null && budget !== undefined)
    rows.push(
      <RuleRow key="budget" icon={GaugeIcon} title={`${plural(budget, "email", "emails")} a day`}>
        <span className="mt-1.5 block h-1.5 w-full max-w-64 rounded-full bg-border" aria-hidden>
          <span className={cn("block h-1.5 rounded-full", used >= 100 ? "bg-warning" : "bg-chart-1")} style={{ width: `${used}%` }} />
        </span>
        <span className="mt-1 block tabular-nums">
          {s.sent_today} sent today, {s.budget_left_today ?? 0} left. Counts everyone and everything together.
        </span>
      </RuleRow>,
    );
  if (r.fit_grade_at_least || r.countries?.length)
    rows.push(
      <RuleRow key="who" icon={UsersRoundIcon} title="Who a first email may go to">
        {[r.fit_grade_at_least && `Fit grade ${r.fit_grade_at_least} or better`, r.countries?.length && `in ${r.countries.join(", ")}`].filter(Boolean).join(", ")}
        . People who replied or are customers aren't limited.
      </RuleRow>,
    );
  if (r.never_say?.length)
    rows.push(
      <RuleRow key="what" icon={BanIcon} title="Never sends an email that says">
        <Chips items={r.never_say} />
      </RuleRow>,
    );
  if (r.replies_mentioning?.length)
    rows.push(
      <RuleRow key="escalate" icon={MessageSquareWarningIcon} title="Hands a conversation to you when a reply mentions">
        <Chips items={r.replies_mentioning} />
      </RuleRow>,
    );
  if (s.autonomy) rows.push(<AutonomyRow key="autonomy" a={s.autonomy} />);
  if (r.agents)
    rows.push(
      <RuleRow key="agents" icon={BotIcon} title="What AI agents may do">
        {Object.entries({ default: r.agents.default ?? ["read"], ...r.agents }).map(([name, caps]) => (
          <span key={name} className="mt-1 flex flex-wrap items-center gap-1">
            <span className="me-1">{name === "default" ? "Any agent" : <code className="font-mono text-[11.5px]">--as {name}</code>}</span>
            <Chips items={caps} inline />
          </span>
        ))}
        <span className="mt-1 block">Tools outside the list are hidden from the agent and refused if it tries.</span>
      </RuleRow>,
    );
  return <Panel title="The rules">{rows.length ? rows : <Quiet>The file sets no limits yet.</Quiet>}</Panel>;
}

/** Whether unattended first emails still wait for you, and how far the record is from earning it. */
function AutonomyRow({ a }: { a: Autonomy }) {
  const rec = a.record;
  const earn = a.earn_after;
  const lose = a.lose_on?.complaints ?? 1;
  if (a.level === "send" || !rec || !earn)
    return (
      <RuleRow icon={KeyRoundIcon} title="Sends first emails on its own">
        {a.since ? `Earned ${ago(a.since)}. ` : ""}Inside the budget and every rule above. {lose === 1 ? "One complaint" : `${lose} complaints`} puts them back in your approval queue.
      </RuleRow>
    );
  const done = earn.sends ? Math.min(100, (rec.sends / earn.sends) * 100) : 100;
  const rate = rec.sends ? rec.bounced / rec.sends : 0;
  const bouncy = rate >= earn.bounce_rate_below;
  const complained = rec.complaints > earn.complaints;
  return (
    <RuleRow icon={KeyRoundIcon} title="First emails wait for your approval, until earned">
      <span className="mt-1.5 block h-1.5 w-full max-w-64 rounded-full bg-border" aria-hidden>
        <span className="block h-1.5 rounded-full bg-chart-1" style={{ width: `${done}%` }} />
      </span>
      <span className="mt-1 block tabular-nums">
        {rec.sends} of {earn.sends} sends,{" "}
        <span className={cn(bouncy && "text-warning-foreground")}>
          {pct(rate)} bounced (under {pct(earn.bounce_rate_below)} needed)
        </span>
        ,{" "}
        <span className={cn(complained && "text-error-foreground")}>
          {rec.complaints === 0 ? "no complaints" : plural(rec.complaints, "complaint", "complaints")}
        </span>
        . Then schedules, workflows and sequences send on their own, inside the budget.
      </span>
    </RuleRow>
  );
}

function Ledger({ s }: { s: Status }) {
  const l = s.ledger;
  const mark = l.ok ? (
    <Badge variant="success">
      <ShieldCheckIcon /> Chain intact
    </Badge>
  ) : (
    <Badge variant="error">
      <CircleAlertIcon /> Broken at entry {l.at}
    </Badge>
  );
  return (
    <Panel title="Ledger" count={l.entries} action={l.entries ? mark : undefined}>
      {!l.ok && (
        <p className="border-b border-border bg-error-surface px-3.5 py-2 text-xs text-error-foreground">
          {(l.problem ?? "").replace(/^./, (c) => c.toUpperCase())}. The entries before it still check; from there on, the record can't be trusted.
        </p>
      )}
      {s.entries.length ? (
        s.entries.map((e) => {
          const a = ACTORS[e.actor.split(" ")[0]] ?? ACTORS.you;
          const whom = e.detail.erased ? "erased at their request" : e.detail.email || "";
          const what = said(e);
          const asked = e.actor.includes("(") ? e.actor : a.word;
          return (
            <Row key={e.id} className={cn("items-center gap-2.5 py-2", !l.ok && e.id === l.at && "bg-error-surface/60 shadow-[inset_2px_0_0] shadow-error")}>
              <span className="w-9 shrink-0 text-end font-mono text-[11px] text-muted-foreground tabular-nums max-sm:hidden">{e.id}</span>
              <span className="flex size-6 shrink-0 items-center justify-center rounded-md border border-border text-muted-foreground" title={e.actor}>
                <a.icon className="size-3" aria-label={a.word} />
              </span>
              <div className="min-w-0 flex-1">
                <p className="line-clamp-2 text-[13px] leading-5">
                  <span className={cn("font-medium", (e.action === "hold" || refused(e)) && "text-warning-foreground", (e.action === "error" || e.action === "complaint") && "text-error-foreground")}>{refused(e) ? "Refused" : (ACTION_WORD[e.action] ?? e.action)}</span>
                  {what && <span className="text-muted-foreground"> · {what}</span>}
                </p>
                <p className="truncate text-xs text-muted-foreground">
                  {whom && <span className={cn(e.detail.erased && "italic")}>{whom} · </span>}
                  {asked}
                </p>
              </div>
              <span className="shrink-0 text-xs text-muted-foreground tabular-nums">{ago(e.ts)}</span>
            </Row>
          );
        })
      ) : (
        <Quiet>Empty so far. Every real send and hold, and every change an AI agent makes, is written here.</Quiet>
      )}
      {l.entries > 0 && (
        <p className="border-t border-border px-3.5 py-2 text-xs text-muted-foreground">
          Each entry carries the hash of the one before, like a git history. Head <span className="font-mono">{l.head.slice(0, 12)}</span>
          {l.erased ? `, ${plural(l.erased, "entry", "entries")} erased at a person's request` : ""}.
        </p>
      )}
    </Panel>
  );
}

export function Autopilot() {
  const res = useApi<Status>("/api/autopilot");
  const [writing, setWriting] = useState(false);
  const s = res.data;
  const init = () => {
    setWriting(true);
    void api
      .post("/api/autopilot/init")
      .then(() => {
        toast("Wrote constitution.toml");
        void res.reload();
      })
      .catch((e: unknown) => fail(e instanceof Error ? e.message : String(e)))
      .finally(() => setWriting(false));
  };
  return (
    <>
      <PageHeader
        section={SECTION}
        page="autopilot"
        actions={
          <Button size="sm" variant="outline" className="max-md:h-10" onClick={() => void res.reload()} disabled={res.loading}>
            {res.loading && <Spinner />} Check again
          </Button>
        }
      />
      <Body>
        {res.error && <ErrorNote message={res.error} onRetry={() => void res.reload()} />}
        {!s && !res.error && <LoadingRows rows={6} />}
        {s && (
          <>
            <div className="flex flex-wrap items-start gap-3">
              <div className="min-w-0 flex-1">
                <p className="text-[15px] font-medium">
                  {!s.in_force ? "No constitution yet." : s.error ? "Sending is stopped." : "Every email obeys these rules, whoever asks."}
                </p>
                <p className="text-[13px] text-muted-foreground">
                  {!s.in_force
                    ? "The usual limits apply: warm-up, suppression and outreach.txt. A constitution adds limits an AI agent can't talk its way around."
                    : s.error
                    ? "constitution.toml has a mistake, so nothing sends until it's fixed. A typo never quietly removes a limit."
                    : "You, a schedule, a workflow or an AI agent: anyone can propose an email, and these are checked underneath before it goes."}
                </p>
              </div>
              {!s.in_force && (
                <Button size="sm" onClick={init} disabled={writing} className="max-md:h-10">
                  {writing && <Spinner />} Write a starter constitution
                </Button>
              )}
            </div>
            {s.error && <ErrorNote message={s.error} />}
            <div className="grid items-start gap-5 lg:grid-cols-2">
              {s.in_force && !s.error ? <RulesPanel s={s} /> : null}
              <Ledger s={s} />
            </div>
            <p className="text-xs text-muted-foreground">
              {s.in_force ? "Edit" : "It lives at"} <span className="font-mono">{s.file}</span>
              {s.in_force ? ", then Check again." : "."} In the terminal: <span className="font-mono">openleads constitution</span> and <span className="font-mono">openleads ledger verify</span>.
            </p>
          </>
        )}
      </Body>
    </>
  );
}
