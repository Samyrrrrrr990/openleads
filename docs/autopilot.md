# Autopilot: a constitution and a ledger

AI agents can already find leads, write emails and read replies. Almost nobody lets
them send, because the limits live in a prompt, and a prompt can be talked out of
anything. OpenLeads puts the limits in a file the engine checks underneath every send,
whoever asked for it, and keeps a record of what happened that can't be quietly
rewritten.

```sh
openleads constitution init      # write a starter constitution.toml to edit
openleads constitution           # what's in force, and today's budget
openleads ledger                 # the latest sends, holds and agent actions
openleads ledger verify          # check the hash chain from the first entry
```

In the app it's **Settings → Autopilot**.

## The constitution

`~/.openleads/constitution.toml` (or `$OPENLEADS_HOME/constitution.toml`):

```toml
[budget]
emails_per_day = 40                   # every email sent, from everyone, together

[who]
fit_grade_at_least = "B"              # A, B, C or D
countries = ["US", "CA", "GB"]        # two-letter codes; an unknown country is held

[what]
never_say = ["guarantee", "risk-free", "act now"]

[escalate]
replies_mentioning = ["price", "contract", "legal", "complaint"]
```

Every rule is optional. What each one does:

| Rule | What it holds |
|---|---|
| `[budget] emails_per_day` | Real sends past this many today, counting you, schedules, workflows and agents together. It sits on top of warm-up; whichever is lower wins. |
| `[who] fit_grade_at_least` | First emails to people whose fit grade (Settings → ICP scoring) is below it. |
| `[who] countries` | First emails to people outside these countries, or whose country isn't known. |
| `[what] never_say` | Any email whose subject or body has one of these phrases, as whole words, in any case. |
| `[escalate] replies_mentioning` | A reply with one of these words goes to a person: it shows on Today as needing you, and nothing more is sent to that contact until you mark the reply handled. |

"First emails" means people who haven't replied and aren't customers. Once someone
writes back, `[who]` no longer applies to them; `[what]`, `[escalate]` and the budget
always do.

Held emails say why, in the send results, on the contact's timeline and on Today
("2 emails were held by your constitution").

### A mistake stops sending

A file that doesn't read (a typo in a key, a grade of "E", a country it doesn't know)
holds every email, previews included, until it's fixed. Today says so, and
`openleads constitution` names the line. That's deliberate: a typo that quietly removed
a limit would be worse than one that stops everything.

### Agents can read it

The `get_constitution` MCP tool gives an agent the rules in plain words, today's budget
and the ledger's state, so it can plan within them instead of finding out by being
held. `approve_draft` and every other send path still check underneath.

## The ledger

Every real send, every hold, every failed send, every MCP tool call that changes
something and every Glass Box erase is appended to the ledger, with who asked. So is
the text of `constitution.toml`, whenever it changed since the last send:

| Actor | Means |
|---|---|
| `you` | the CLI, the app, or the chat |
| `agent` | an MCP client such as Claude or Cursor |
| `schedule` | `openleads schedule` runs |
| `workflow` | a workflow's send step |

Each entry carries the hash of the one before it, the way each git commit carries its
parent. `openleads ledger verify` walks the chain from the first entry and names the
first one that was edited, removed or reordered.

What it can't see on its own is entries cut off the end. `verify` prints the newest
hash (the head); note it somewhere else now and then, and a later `verify` that shows
an older head means the end was cut.

### Erasing someone keeps the chain

Personal details sit outside the chain's hash: an entry hashes a fingerprint of its
details, not the details themselves. When a person asks to be erased, their details
are blanked and the entry stays, with its time, who asked and what happened, so the
chain still checks and says how many entries were erased. Email bodies are never kept
in the ledger, only a SHA-256 of each one.

## What this does and doesn't protect against

It protects you from an agent acting through OpenLeads: an MCP client, a workflow, a
schedule. Whatever it proposes, the send path checks the file.

It doesn't protect you from something that can write to your home folder. An agent
with shell access could edit `constitution.toml` itself. The next send ledgers the
changed file's text, so the edit shows, but it isn't prevented. Don't give an agent
write access to `~/.openleads`.

## Coming next

The [roadmap](../ROADMAP.md#5-autopilot-with-a-constitution) has the rest: earned
autonomy (an agent starts by proposing, earns a small daily budget after a clean
track record, and loses it on one complaint), scoped MCP tokens, and a weekly model
spend budget. Discussion: [RFC #38](https://github.com/Samyrrrrrr990/openleads/issues/38).
