# outreach.txt

**Draft 1, December 2026.** A way for a company to say how it wants to be contacted
by people it doesn't know yet, and what it's looking for. Discussion:
[RFC #34](https://github.com/Samyrrrrrr990/openleads/issues/34).

A website can tell crawlers what to skip (`robots.txt`) and tell security researchers
where to write (`security.txt`). It has no way to tell a salesperson "not by email",
"write to this address instead", or "we're shopping for payroll software this
quarter". So everyone guesses, and the inbox fills with guesses.

`outreach.txt` is a small text file that answers those questions. OpenLeads reads it
for every company it finds and follows it before anything is sent. Any other tool can
do the same: the format is below, and it's free to implement.

**Write one for your company** in your browser, and check an existing one, at
[samyrrrrrr990.github.io/openleads/outreach-txt](https://samyrrrrrr990.github.io/openleads/outreach-txt/).

## An example

```text
# https://example.com/.well-known/outreach.txt
Policy: ask-first
Contact: mailto:vendors@example.com
Wanted: payroll software, SOC 2 auditors
Unwanted: SEO, lead generation, offshore development
Frequency: 1/quarter
Expires: 2027-12-31
```

Read aloud: "Ask before you pitch. Write to vendors@example.com, not to our people.
We're looking for payroll software and SOC 2 auditors. Don't send us SEO or lead
generation. Once a quarter at most. This was true until the end of 2027."

## Where it lives

- Serve it at `https://<domain>/.well-known/outreach.txt`. A sender that finds
  nothing there may also try `https://<domain>/outreach.txt`.
- It covers email addresses at exactly that domain: the file at `example.com` speaks
  for `@example.com` addresses.
- Plain text, UTF-8, at most 32 KiB. A redirect is fine as long as it stays on the
  same domain (or its `www.` form). A sender ignores a file served over plain HTTP,
  a file reached through a redirect to another domain, and anything that is HTML.

## The format

One field per line, `Name: value`. Field names aren't case-sensitive. Blank lines and
lines starting with `#` are ignored, and so are fields a sender doesn't know, so new
fields can be added later without breaking anyone.

| Field | Value | How many | What it means |
|---|---|---|---|
| `Policy` | `open`, `ask-first` or `no-cold-email` | at most one | How you feel about cold email. Missing means `open`. |
| `Contact` | a `mailto:` or `https:` URI | any, best first | Where cold outreach should go instead of to your people. |
| `Wanted` | topics, separated by commas | any | What you're looking for. A sender may mention it. |
| `Unwanted` | topics, separated by commas | any | What you don't want to be pitched. |
| `Frequency` | `<n>/<day\|week\|month\|quarter\|year>` | at most one | The most cold emails you want from one sender, across your whole domain. |
| `Agent` | an `https:` URI | any | An endpoint (for example an MCP server) where a seller's agent can ask yours first. Informational in Draft 1. |
| `Expires` | a date or date-time (RFC 3339) | at most one, recommended | When to stop trusting the file. |
| `Canonical` | an `https:` URI | any | Where this file is meant to live. |

## What a sender must do

These rules apply to **cold** email: a message to someone who hasn't written to you
first and isn't already your customer. Once a person replies, the conversation is
theirs to continue and the file no longer applies to it.

1. **`Policy: no-cold-email`.** Send no cold email to any address at the domain,
   including the `Contact` addresses.
2. **`Contact`.** If any `Contact` is a `mailto:` address, send cold email only to
   one of those addresses. If every `Contact` is a web page, use that page instead of
   email.
3. **`Unwanted`.** Don't send a cold email about a listed topic.
4. **`Policy: ask-first`.** Send at most one cold email to each person, and no
   follow-ups until they reply. That one email should ask whether you may tell them
   more, not make the whole pitch.
5. **`Frequency`.** Across every address at the domain, send at most `n` cold emails
   in each rolling period (a day, 7 days, 30 days, 91 days or 365 days).
6. **`Expires`.** After the date, a file can still say no but can't say yes: keep
   following `Policy`, `Contact`, `Unwanted` and `Frequency`, and ignore `Wanted`.

A sender that can't fetch the file (a timeout, a server error) should treat that as
"no file" for this send, and try again next time. A file that answers 404 means the
company hasn't published one.

## How topics match

A topic matches a message when its words appear together and in order, ignoring case,
punctuation and a trailing plural `s`. `Unwanted: lead generation` matches "we do lead
generation for agencies" and "Lead-Generation services". It doesn't match "a lead on
generation Z", where the words are apart. Senders check the subject, the body and their own description of what
they're selling.

Short, plain topics work best: `SEO`, `payroll software`, `offshore development`.

## What OpenLeads does with it

- **Finding.** Every lead from a company with a file carries what it says, in JSON
  output as `outreach`, and in the app on the person's panel.
- **Sending.** Every send, preview and dry run included, goes through the rules
  above. A held email comes back as `skipped` with the reason, for example
  `held: example.com's outreach.txt asks for cold email to go to vendors@example.com`,
  goes on the contact's timeline, and shows up in Today.
- **Sequences.** A held step ends that person's sequence, except a `Frequency` hold,
  which waits and tries again when the period allows.
- **Writing.** `Wanted` becomes a fact the writer may quote ("you listed payroll
  software in your outreach.txt"), and it adds to the person's fit score when it
  matches what you sell.
- **Checking a file.** `openleads outreach-txt check example.com` fetches it and
  explains what each line means and what OpenLeads would do. `openleads outreach-txt
  new` writes one for your own company.

There's no setting to turn this off. A company that publishes a file is telling every
sender something, and OpenLeads listens by default.

## Why a company would publish one

- Less junk: senders that respect the file stop emailing your engineers about SEO.
- Better vendors: the ones who know what you want write to the right inbox, about the
  right thing, at a pace you chose.
- It costs one text file, and you can change your mind with an edit.

## Open questions for Draft 2

- Should `Agent` define a small protocol, or just point to one?
- Should a file be able to cover subdomains?
- Is `Frequency` per sender enough, or do companies want a total across all senders?

Join the discussion in [RFC #34](https://github.com/Samyrrrrrr990/openleads/issues/34).
