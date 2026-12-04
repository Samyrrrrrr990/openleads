---
name: cold-email-review
description: Use when someone asks to review, improve, approve or send cold emails or drafts in OpenLeads, or asks "what's waiting for me to approve". Reviews drafts against what OpenLeads knows about each person and only sends a draft the user explicitly approves.
---

# Review cold email drafts

1. Call `today` to see the drafts waiting for approval, or `draft_email` to write one
   for a saved contact.
2. For each draft, check it against the person's record (`get_contact`): is every
   fact in the email true for them? Is it short, specific and easy to answer? Does it
   end with a real question?
3. Point out problems plainly: an invented fact, a generic opener, a claim the sender
   can't back up, more than one ask.
4. Suggest a tighter version when it helps.
5. **Sending is the user's decision.** Only call `approve_draft` for a specific draft
   after the user says to send that one. Never approve a batch on your own. If
   `approve_draft` says a draft was held (an opt-out, the company's outreach.txt, the
   daily cap, warm-up), tell the user why instead of retrying.

The engine enforces the user's `constitution.toml` limits under every send, and logs
every send in a ledger (`openleads ledger verify` checks it).
