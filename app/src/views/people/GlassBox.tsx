import { CopyIcon, EraserIcon, MailIcon, ReceiptTextIcon, ScanEyeIcon } from "lucide-react";
import { useState } from "react";

import { Button } from "~/components/ui/button";
import { Dialog, DialogDescription, DialogFooter, DialogHeader, DialogPanel, DialogPopup, DialogTitle } from "~/components/ui/dialog";
import { Spinner } from "~/components/ui/spinner";
import { api } from "~/lib/api";
import { fail, toast } from "~/lib/toast";

interface Receipt {
  receipt: { email: string; name: string; emails: { subject: string; date: string }[] };
  text: string;
}

const ERASE_ASKED = "asked to be erased";

/** Glass Box on the person panel: what they'll read about how you found them, their
 *  receipt, and erasing them for good. */
export function GlassBox({
  email,
  name,
  footer,
  suppressed,
  onErased,
}: {
  email: string;
  name: string;
  footer: string;
  suppressed: string;
  onErased: () => void;
}) {
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [showReceipt, setShowReceipt] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const who = name || email;
  const asked = suppressed === ERASE_ASKED;

  const openReceipt = async () => {
    setShowReceipt(true);
    try {
      setReceipt(await api.get<Receipt>(`/api/people/receipt?email=${encodeURIComponent(email)}`));
    } catch (e) {
      setShowReceipt(false);
      fail(e);
    }
  };

  const erase = async () => {
    setBusy(true);
    try {
      await api.post("/api/people/erase", { email });
      toast(`Erased ${who}. OpenLeads won't add them again.`);
      setConfirm(false);
      onErased();
    } catch (e) {
      fail(e);
      setBusy(false);
    }
  };

  const copy = (text: string) => navigator.clipboard?.writeText(text).then(() => toast("Copied"), () => fail("Couldn't copy"));

  return (
    <section className="border-b border-border px-5 py-4" aria-label="Glass Box">
      {asked && (
        <div className="mb-3 flex items-start gap-2 rounded-lg bg-warning/8 px-3 py-2.5 text-[13px] leading-5 text-warning-foreground dark:bg-warning/12">
          <EraserIcon className="mt-0.5 size-3.5 shrink-0" />
          <div className="min-w-0 flex-1">
            <div className="font-medium">{who} asked you to erase their data</div>
            <div className="opacity-90">OpenLeads stopped emailing them. Erasing deletes everything you keep about them.</div>
            <Button size="xs" variant="outline" className="mt-2 bg-background" onClick={() => setConfirm(true)}>
              <EraserIcon /> Erase {who}
            </Button>
          </div>
        </div>
      )}

      <div className="mb-2 flex items-center gap-2">
        <ScanEyeIcon className="size-3.5 text-muted-foreground" />
        <h3 className="text-xs font-medium text-muted-foreground">What they'll read at the end of a cold email</h3>
      </div>
      <p className="rounded-lg border border-border bg-muted/40 px-3 py-2.5 text-[13px] leading-5 whitespace-pre-line text-muted-foreground">{footer}</p>

      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        <Button size="xs" variant="outline" onClick={() => void openReceipt()} title="Everything you keep about them, as a reply you can send">
          <ReceiptTextIcon /> Receipt
        </Button>
        {!asked && (
          <Button size="xs" variant="ghost-destructive" onClick={() => setConfirm(true)} title="Delete everything about them, for good">
            <EraserIcon /> Erase
          </Button>
        )}
      </div>

      <Dialog open={showReceipt} onOpenChange={(o) => !o && setShowReceipt(false)}>
        <DialogPopup className="sm:max-w-lg">
          <DialogHeader>
            <DialogTitle>{who}'s receipt</DialogTitle>
            <DialogDescription>Everything you keep about them and how you got it, written to them. Send it when someone asks where you got their email.</DialogDescription>
          </DialogHeader>
          <DialogPanel>
            {receipt ? (
              <pre className="rounded-lg border border-border bg-muted/40 px-3.5 py-3 font-sans text-[13px] leading-5 whitespace-pre-wrap">{receipt.text}</pre>
            ) : (
              <p className="flex items-center gap-2 text-[13px] text-muted-foreground">
                <Spinner className="size-3.5" /> Gathering it
              </p>
            )}
          </DialogPanel>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setShowReceipt(false)}>
              Close
            </Button>
            <Button variant="outline" disabled={!receipt} onClick={() => receipt && copy(receipt.text)}>
              <CopyIcon /> Copy
            </Button>
            <Button
              disabled={!receipt}
              title="Opens your mail app, so it goes from your own address"
              render={<a href={`mailto:${encodeURIComponent(email)}?subject=${encodeURIComponent("What I have about you")}&body=${encodeURIComponent(receipt?.text ?? "")}`} />}
            >
              <MailIcon /> Email it to them
            </Button>
          </DialogFooter>
        </DialogPopup>
      </Dialog>

      <Dialog open={confirm} onOpenChange={(o) => !o && !busy && setConfirm(false)}>
        <DialogPopup className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>Erase {who}?</DialogTitle>
            <DialogDescription>
              This deletes them from every part of OpenLeads: the contact, notes, timeline, tasks, drafts, sequences and send log. Only a hash of {email} stays, so no search or import can add them back. It can't be undone.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" disabled={busy} onClick={() => setConfirm(false)}>
              Cancel
            </Button>
            <Button variant="destructive" disabled={busy} onClick={() => void erase()}>
              {busy ? <Spinner /> : <EraserIcon />} Erase for good
            </Button>
          </DialogFooter>
        </DialogPopup>
      </Dialog>
    </section>
  );
}
