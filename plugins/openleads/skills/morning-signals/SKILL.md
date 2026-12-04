---
name: morning-signals
description: Use when someone asks what's new with their accounts or pipeline, wants a morning sales briefing, asks which companies are hiring, launched, or changed something, or asks "what needs me today". Reads OpenLeads' Today view and buying signals, each linked to its source.
---

# Morning briefing from OpenLeads

1. Call `today` for what needs the user now: replies waiting, emails to approve, tasks
   due and new signals.
2. Call `list_signals` for what changed at their companies: new job postings, a launch
   or story on Hacker News, a new subdomain, a new public repo, a changed tool stack, a
   business new on the map.
3. Write a short briefing, most actionable first:
   - replies waiting (who, and one line on what they said);
   - signals worth acting on, each with its source link so the user can check it;
   - emails waiting for approval and tasks due today.
4. Offer actions without taking them: "Draft emails to the 3 people we have at Acme
   about their new sales hire?" On a yes, use `draft_from_signal`. Those drafts open
   with the signal and wait for approval.

Keep the source link on every signal. Don't summarize a signal into something its
source doesn't say.
