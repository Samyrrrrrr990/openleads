import { ArrowRightIcon } from "lucide-react";
import { useState } from "react";

import { Button } from "~/components/ui/button";
import { Input } from "~/components/ui/input";
import { href, navigate } from "~/lib/router";
import { ask } from "~/views/today/useAsk";

/** "https://www.Acme.com/pricing" -> "acme.com", or "" when it isn't a website. Pure. */
export function siteOf(text: string): string {
  const host = text.trim().toLowerCase().replace(/^https?:\/\//, "").replace(/^www\./, "").split(/[/?#]/)[0] ?? "";
  return /^[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,24}$/.test(host) ? host : "";
}

/** What the first box asks for: a website's customers, or the search as it was typed. Pure. */
export function firstRequest(who: string, place: string): string {
  const site = siteOf(who);
  const near = place.trim() ? ` in ${place.trim()}` : "";
  if (site) return `find customers for ${site}${near}`;
  const what = who.trim();
  return near && !/\bin\s+\S/i.test(what) ? `find ${what}${near}` : /^(find|email|who)\b/i.test(what) ? what : `find ${what}`;
}

/** An empty workspace asks one question instead of showing a page of zeros. */
export function FirstRun() {
  const [who, setWho] = useState("");
  const [place, setPlace] = useState("");
  const go = () => {
    if (!who.trim()) return;
    void ask(firstRequest(who, place));
    navigate("ask");
  };
  return (
    <section className="mx-auto flex w-full max-w-[34rem] flex-col gap-6 py-[9vh] max-md:py-6">
      <div>
        <h2 className="text-2xl font-semibold tracking-tight">What's your website?</h2>
        <p className="mt-1.5 text-[15px] leading-6 text-muted-foreground">OpenLeads reads it, says who buys from you, and finds them. You see the plan before anything runs.</p>
      </div>
      <form
        className="flex flex-col gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          go();
        }}
      >
        <label className="flex flex-col gap-1.5 text-[13px] font-medium">
          Your website, or who you want to reach
          <Input value={who} onChange={(e) => setWho(e.target.value)} placeholder="acme.com, or dentists" autoFocus autoCapitalize="none" spellCheck={false} />
        </label>
        <label className="flex flex-col gap-1.5 text-[13px] font-medium">
          <span>
            City or country <span className="font-normal text-muted-foreground">(only if your customers are local)</span>
          </span>
          <Input value={place} onChange={(e) => setPlace(e.target.value)} placeholder="Austin" />
        </label>
        <Button type="submit" disabled={!who.trim()} className="self-start max-md:h-11 max-md:self-stretch">
          Show me the plan <ArrowRightIcon />
        </Button>
      </form>
      <p className="border-t border-border pt-4 text-[13px] leading-6 text-muted-foreground">
        Already have a list?{" "}
        <a className="font-medium text-foreground underline underline-offset-2" href={href("people", "import")}>
          Import a CSV
        </a>
        . Want to skip cold emails where you can?{" "}
        <a className="font-medium text-foreground underline underline-offset-2" href={href("people", "known")}>
          See who you already know
        </a>
        .
      </p>
    </section>
  );
}
