# Glass Box

The person who gets a cold email can't see how they were found. OpenLeads can, because
it records where every address came from. Glass Box tells them, keeps what you hold
about them in plain view, and makes "erase" mean erase.

None of it needs a server. The notice travels in the email, the receipt goes in a
reply, and "erase" arrives as one.

## What every cold email says

A cold email ends with a short paragraph:

```text
--
Why you're getting this: you're VP of Finance at Acme, and your
address is published on acme.com/team. Reply "stop" and I won't
write again, or "erase" and I'll delete everything I have about you.
```

The middle part comes from how the address was found:

| How OpenLeads got it | What they read |
|---|---|
| Published on the company's site | your address is published on acme.com/team |
| In their public GitHub commits | your address is in your public GitHub commits |
| A source listed it (Hacker News, PyPI, GitHub...) | your address is in your post on Hacker News |
| The company's outreach.txt named it | acme.com's outreach.txt lists this address for cold email |
| You imported it | your address was in a contact list I imported |
| You added it by hand | I had your address saved in my contacts |
| The mail server confirmed a built address | I built your address from your name, and acme.com's mail server confirmed it |
| Built from a format seen at the company | I built your address from the format other people at acme.com use |
| A guess | I guessed your address from the most common format at acme.com, so sorry if it reached the wrong person |

You see the paragraph on the person's panel ("What they'll read") and under every
draft waiting in Today before you approve it. Replies in an ongoing conversation keep
the short P.S. instead. To turn the notice off: `openleads config set glass_box false`
(GDPR Article 14 still expects you to tell people where you got their data).

## Replies that act

- **"stop"** (or "unsubscribe", "remove me", "take me off") unsubscribes them.
- **"erase"** (or "delete my data", "forget me", "right to be forgotten") stops all email
  to them at once and adds a high-priority task. Erasing is one click on their panel, so
  a misread reply can't delete anyone by itself.
- **"Where did you get my email?"** gets their receipt as the suggested answer in Today.

## The receipt

Everything you keep about one person, written to them:

```text
Here's everything I have about you, and how I got it.

How I found you: your address is published on acme.com/team
(first seen 1 Dec 2026).
Why I wrote: you're VP of Finance at Acme.

What I keep:
  Name: Jane Doe
  Email: jane@acme.com
  Title: VP of Finance
  Company: Acme
  Location: Austin, US
  Stage: New
Emails I've sent you: 1 (last on 2 Dec 2026)

Reply "erase" and I'll delete all of it and won't add you again.
```

Open it from their panel (**Receipt**, then Copy or Email it to them), from the command
line (`openleads receipt jane@acme.com --reply`), or from an agent (the
`contact_receipt` MCP tool).

## Erase

**Erase** on the panel, or `openleads erase jane@acme.com`, deletes the person from
every part of the workspace: the contact, tags, lists, notes, timeline, tasks, drafts,
sequence enrollments and the send log. Deals keep their numbers and lose the contact.

What stays is a SHA-256 of the address in the suppression list, marked "erased at
their request". It's enough to refuse them if a later search, import or hand-add finds
them again, and nothing more.

## One Unsubscribe

Unsubscribing from one sender does nothing about the next one. A One Unsubscribe list
fixes that for everyone who shares it: a team, an agency, or a community.

```sh
openleads optout publish ./optout       # everyone who asked you to stop or erase them
```

Host the folder anywhere (GitHub Pages works), then on every install that should honor
it:

```sh
openleads config set optout_lists https://you.github.io/optout/
openleads optout check jane@acme.com
```

Before every email, OpenLeads checks each list. The list only ever sees the first two
characters of a SHA-256 hash, which thousands of addresses share, and the match happens
on your machine. Only people who asked are published: unsubscribes and erase requests,
never bounces or your own do-not-contact list. Publishing again merges, so teammates can
share one folder. The file format is in [one-unsubscribe.md](one-unsubscribe.md).
