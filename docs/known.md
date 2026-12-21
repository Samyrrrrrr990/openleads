# Who you already know

A warm introduction beats a cold email. Before you write to a stranger at a company,
`openleads know` tells you who you already know there:

```text
$ openleads know heliopay.example

  ◆ You know 1 at heliopay.example
  Colin Mbeki                 7 emails between you, last in Sep 2026
                              Partnerships, colin@heliopay.example

  Next: openleads know heliopay.example --intro   (a note asking who to talk to)
```

(That's the invented demo workspace.)

Services that do this ask you to connect your whole mailbox to their cloud. OpenLeads runs on
your computer, so your mail never has to leave it.

## Set it up once

Use either one, or both.

**Your mailbox**, if you've connected it with `openleads setup`:

```bash
openleads know --mail
```

**Your LinkedIn connections.** On LinkedIn, open Settings, then Data privacy, then Get a copy of
your data, and pick Connections. When the file arrives:

```bash
openleads know --import Connections.csv
```

A contacts file (`.vcf`, or the CSV Google Contacts exports) and a mailbox export (`.mbox`, from
Google Takeout or Apple Mail) work the same way. In the app it's **People, Who you know**.

## Then use it

```bash
openleads know                     # every company you've saved where you know someone
openleads know acme.com            # one company, by website or exact name
openleads know acme.com --intro    # and a short note asking who to talk to
openleads "who do I know at acme.com?"
```

It also shows up where you need it:

- after a search, when you know someone at a company it found;
- next to an email waiting for approval, so you can ask for an introduction first;
- on a person's page in the app;
- in your AI assistant, as the `who_do_i_know` tool ([MCP](./mcp.md)).

The `--intro` note is a starting point. OpenLeads never sends it: you know this person, and it
doesn't.

## What counts as knowing someone

- **Mail both ways.** You wrote to them and they wrote back. A newsletter you never answered and a
  cold email nobody answered don't count.
- **A LinkedIn connection.** The export usually has a company name and no email address, so it's
  matched by the exact company name ("Acme" matches "Acme, Inc.", not "Acme Robotics"), or by a
  website with that name (acme.com). The answer repeats the company LinkedIn lists, and says when
  only the website's name matched, so you can check. It's as current as your export: people change
  jobs.
- **A contact card** in the file you import.

Left out: no-reply and shared addresses like support@, mailing lists, your own addresses, your
colleagues, and anyone who unsubscribed or asked to be erased.

## What it reads, and where it goes

- From your mailbox it asks for the **From, To, Cc and Date** lines, plus the two headers that
  mark a mailing list. It never requests subjects or messages, and it opens the mailbox read-only.
- It goes back five years, up to the newest 20,000 messages in each folder. `--years 2` reads less.
- The result is one table in your workspace database (`~/.openleads/openleads.db`): name, address,
  company, how many emails each way, and the date of the last one. Nothing is uploaded.
- An AI assistant you connect with MCP can read it, like the rest of your workspace. If its model
  runs in the cloud, the names it looks up go there too.
- `openleads know --forget` deletes all of it. Erasing a person (`openleads erase`) removes them
  here too.
