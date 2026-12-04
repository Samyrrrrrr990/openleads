import { useState } from "react";

import { PageHeader } from "~/components/shell/PageHeader";
import type { Section } from "~/components/shell/sections";
import { Spinner } from "~/components/ui/spinner";
import { DEMO, INSTALL } from "~/lib/demo";

/**
 * A screen the app hasn't rebuilt yet (the workflow editor, compose, import...), shown
 * from the classic dashboard inside the app's shell. Same server, same data; the classic
 * page hides its own sidebar when it's embedded and follows the app's theme.
 */
export function Embedded({ section, page, path, label }: { section: Section; page?: string; path: string; label: string }) {
  const [loaded, setLoaded] = useState(false);
  if (DEMO)
    return (
      <>
        <PageHeader section={section} page={page} />
        <div className="grid flex-1 place-items-center p-8 text-center text-sm text-muted-foreground">
          <p className="max-w-sm leading-6">
            {label} isn't in the browser demo. Install OpenLeads to use it:{" "}
            <code className="rounded bg-muted px-1.5 py-0.5 text-foreground">{INSTALL}</code>
          </p>
        </div>
      </>
    );
  return (
    <>
      <PageHeader section={section} page={page} />
      <div className="relative min-h-0 flex-1">
        {!loaded && (
          <div className="absolute inset-0 grid place-items-center text-muted-foreground">
            <Spinner />
          </div>
        )}
        <iframe
          key={path}
          title={label}
          src={`/classic/?embed=1#/${path}`}
          onLoad={() => setLoaded(true)}
          className="absolute inset-0 size-full border-0 bg-background"
        />
      </div>
    </>
  );
}
