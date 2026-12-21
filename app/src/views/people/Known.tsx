import { FileUpIcon, MailIcon } from "lucide-react";
import { useRef, useState } from "react";

import { Avatar, Body, ErrorNote, LoadingRows, Panel, Quiet } from "~/components/app/bits";
import { PageHeader } from "~/components/shell/PageHeader";
import { sectionOf } from "~/components/shell/sections";
import { Button } from "~/components/ui/button";
import { Spinner } from "~/components/ui/spinner";
import { api } from "~/lib/api";
import { ago, num, plural } from "~/lib/format";
import { classic, href } from "~/lib/router";
import { fail, toast } from "~/lib/toast";
import type { KnownPerson } from "~/lib/types";
import { useApi } from "~/lib/use-api";

interface KnownMap {
  people: number;
  sources: Record<string, { ts: number; people: number }>;
  total: number;
  mailbox: boolean;
  companies: { domain: string; name: string; people: KnownPerson[] }[];
}

function Source({ icon: Icon, title, note, done, children }: { icon: typeof MailIcon; title: string; note: string; done?: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2 border-b border-border px-3.5 py-3 last:border-b-0">
      <Icon className="size-4 shrink-0 text-muted-foreground" />
      <div className="min-w-48 flex-1">
        <p className="text-[13px] font-medium">{title}</p>
        <p className="text-xs leading-5 text-muted-foreground">{done || note}</p>
      </div>
      {children}
    </div>
  );
}

/** Your saved companies where you already know someone: a warm path before a cold email. */
export function KnownPage() {
  const res = useApi<KnownMap>("/api/known");
  const file = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState("");
  const [note, setNote] = useState<{ domain: string; to: string; subject: string; body: string } | null>(null);
  const d = res.data;

  const run = async (what: string, job: () => Promise<{ people: number }>, said: (n: number) => string) => {
    setBusy(what);
    try {
      toast(said((await job()).people));
      await res.reload();
    } catch (e) {
      fail(e);
    }
    setBusy("");
  };
  const pick = async (f?: File) => {
    if (f) await run("file", async () => api.post("/api/known/import", { name: f.name, text: await f.text() }), (n) => `Added ${plural(n, "person", "people")}`);
    if (file.current) file.current.value = "";
  };
  const write = async (domain: string, name: string) => {
    try {
      setNote({ domain, ...(await api.post<{ to: string; subject: string; body: string }>("/api/known/intro", { domain, name })) });
    } catch (e) {
      fail(e);
    }
  };
  const read = (key: string, one: string, many: string) => {
    const s = d?.sources[key];
    return s ? `${num(s.people)} ${s.people === 1 ? one : many}, read ${ago(s.ts)}` : "";
  };

  return (
    <>
      <PageHeader section={sectionOf("people")} page="known" />
      <Body>
        <div>
          <h2 className="text-lg font-semibold tracking-tight">Who you already know</h2>
          <p className="mt-1 max-w-[62ch] text-[13px] leading-5 text-muted-foreground max-md:text-sm">
            An introduction beats a cold email. This checks the companies you've saved against people you already write with or are connected to. It all stays on this computer.
          </p>
        </div>
        {res.error && <ErrorNote message={res.error} onRetry={() => void res.reload()} />}
        {!d && res.loading && <LoadingRows rows={5} />}
        {d && (
          <Panel title="Where it looks">
            <Source
              icon={MailIcon}
              title="Your mailbox"
              note="Reads only the From, To, Cc and Date lines. Never subjects or messages."
              done={read("mail", "person you've traded email with", "people you've traded email with")}
            >
              {d.mailbox ? (
                <Button size="sm" variant="outline" disabled={!!busy} onClick={() => run("mail", () => api.post("/api/known/mail"), (n) => `${plural(n, "person", "people")} you've traded email with`)}>
                  {busy === "mail" && <Spinner />} {d.sources.mail ? "Read again" : "Read my mailbox"}
                </Button>
              ) : (
                <Button size="sm" variant="outline" render={<a href={href("settings", "connections", "mailbox")} />}>
                  Connect mailbox
                </Button>
              )}
            </Source>
            <Source
              icon={FileUpIcon}
              title="LinkedIn or your contacts"
              note="LinkedIn: Settings, Data privacy, Get a copy of your data, Connections. Or a contacts .vcf or CSV."
              done={[read("linkedin", "LinkedIn connection", "LinkedIn connections"), read("contacts", "contact", "contacts")].filter(Boolean).join(". ")}
            >
              <input ref={file} type="file" accept=".csv,.vcf,text/csv,text/vcard" className="hidden" onChange={(e) => void pick(e.target.files?.[0])} />
              <Button size="sm" variant="outline" disabled={!!busy} onClick={() => file.current?.click()}>
                {busy === "file" && <Spinner />} Choose file
              </Button>
            </Source>
          </Panel>
        )}
        {d && d.people > 0 && (
          <Panel title="Companies you've saved where you know someone" count={d.total}>
            {d.companies.length === 0 && <Quiet>None yet. As you find companies, any where you know someone show up here.</Quiet>}
            {d.companies.map((c) => (
              <div key={c.domain || c.name} className="border-b border-border px-3.5 py-3 last:border-b-0">
                <div className="flex items-baseline gap-2">
                  <a className="text-[13px] font-medium hover:underline" href={classic("people", `companies/${encodeURIComponent(c.domain)}`)}>
                    {c.name}
                  </a>
                  <span className="text-xs text-muted-foreground">{c.domain}</span>
                </div>
                {c.people.map((k) => (
                  <div key={k.email || k.url || k.name} className="mt-2 flex flex-wrap items-center gap-x-2.5 gap-y-1">
                    <Avatar name={k.name} email={k.email} />
                    <div className="min-w-40 flex-1">
                      <p className="text-[13px]">
                        {k.name || k.email}
                        {k.title && <span className="text-muted-foreground">, {k.title}</span>}
                      </p>
                      <p className="text-xs text-muted-foreground">{k.how}</p>
                    </div>
                    <Button size="xs" variant="outline" className="max-md:h-10" onClick={() => void write(c.domain, k.name)}>
                      Ask for an intro
                    </Button>
                  </div>
                ))}
                {note?.domain === c.domain && (
                  <div className="mt-3 rounded-lg border border-border bg-muted px-3 py-2.5">
                    <p className="text-xs text-muted-foreground">A start, for you to edit and send yourself{note.to ? ` to ${note.to}` : ""}</p>
                    <p className="mt-1.5 text-[13px] font-medium">{note.subject}</p>
                    <p className="mt-1 text-[13px] leading-5 whitespace-pre-line">{note.body}</p>
                    <div className="mt-2.5 flex gap-2">
                      {note.to && (
                        <Button size="xs" className="max-md:h-10" render={<a href={`mailto:${encodeURIComponent(note.to)}?subject=${encodeURIComponent(note.subject)}&body=${encodeURIComponent(note.body)}`} />}>
                          Open in my mail app
                        </Button>
                      )}
                      <Button size="xs" variant="outline" className="max-md:h-10" onClick={() => navigator.clipboard?.writeText(note.body).then(() => toast("Copied"), () => fail("Couldn't copy"))}>
                        Copy
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </Panel>
        )}
        {d && d.people > 0 && (
          <button
            type="button"
            className="cursor-pointer self-start text-xs text-muted-foreground underline underline-offset-2 hover:text-foreground"
            onClick={() => run("forget", async () => ({ people: (await api.post<{ forgotten: number }>("/api/known/forget")).forgotten }), (n) => `Forgot ${plural(n, "person", "people")}`)}
          >
            Forget all of this
          </button>
        )}
      </Body>
    </>
  );
}
