# The Commons

Paid email finders win on one thing: they've seen a lot of real addresses. Hunter
knows `acme.com` uses `first.last@` because somebody saw it. Every OpenLeads install
learns the same thing the first time it sees a real address at a company, then keeps
it on one laptop.

The Commons is an open dataset of company email formats, and nothing else. It lives in
this repository as [`commons/formats.csv`](../commons/formats.csv), so anyone can read,
diff, fork or mirror it.

```text
domain,format,people,sources,updated
acme.com,{first}.{last},7,benchmark,2026-12-02
```

| Column | Meaning |
|---|---|
| `domain` | A company domain. Never a free-mail domain such as gmail.com. |
| `format` | How the part before the `@` is built: `{first}`, `{last}`, `{f}` (first initial), joined as written, e.g. `{f}{last}` for `jdoe`. |
| `people` | How many different people the format was seen for. Always 3 or more. |
| `sources` | Who reported it, e.g. `benchmark`. |
| `updated` | When the row last changed. |

## Using it

```sh
openleads commons pull      # download it; run it again any time
openleads commons status    # how many formats you have
```

Or press **Get it** on **Settings → Doctor** in the app.

After a pull, when OpenLeads has seen nobody at a company, it builds the address from
the format in the Commons, labels it **pattern** rather than **guessed**, and the
Glass Box notice says so honestly: "I built your address from the format other people
at acme.com use". What your own install has seen always comes first.

A pull downloads the whole file, so nobody learns which companies you look up.

## The rules

- **No names and no addresses**, ever. A row holds a domain, a format and a count.
- **Three different people** at least. A format seen for one person could point at that
  person (`acme.com` uses `{first}` and only Jane was ever seen), so it isn't shared
  until three different people at the domain were seen with it.
- **No free-mail domains.** A Gmail address says nothing about anyone else.
- **Erase reaches it.** OpenLeads counts different people by a short hash, kept only on
  your machine. Erasing someone removes theirs from the count.
- **Sorted and checked.** The file stays sorted by domain and format, and a test in CI
  fails on any row that breaks these rules.
- Anything that breaks a rule is dropped when the file is read, whoever wrote it.

## Where the data comes from

It starts small, and that's on purpose: a row needs three different people seen at one
company, and nothing is padded or bought.

- **The nightly benchmark** adds any format it sees for three or more people (see
  [`.github/workflows/bench.yml`](../.github/workflows/bench.yml)). Its searches are
  mostly local businesses with one published address each, so it rarely qualifies.
- **You**, by pull request. See below.

OpenLeads does not mass-collect addresses to fill the file. A row is only as good as
the real observations behind it.

## Contributing formats

```sh
openleads commons export          # what your workspace could add; nothing is sent
```

This lists the formats your own workspace has seen for three or more different people,
under the same rules. To add them, fork this repository and run:

```sh
openleads commons export --into commons/formats.csv --source your-name
```

Then open a pull request. You see every row before anyone else does, and you can
delete any you'd rather not share: a domain in the file says you've looked at that
company. CI rejects a pull request with a row that breaks the rules, and a maintainer
reviews the rest.

What counts as "seen" is strict: only addresses that were published, on the
company's site or by a source such as a public commit. An address a mail server merely
accepted doesn't count, because `alex@acme.com` existing doesn't say which Alex it
is. Shared mailboxes (`security@`, `sales@`) never count, and neither do people a page
lists as its investors or advisors.

Automatic, anonymous contributions are the next step, once they can be built without
revealing which companies someone looked at. Ideas are welcome in
[RFC #36](https://github.com/Samyrrrrrr990/openleads/issues/36).

## Using a different dataset

```sh
openleads config set commons_url https://example.com/formats.csv
openleads commons pull --from ./formats.csv     # once, from a file
```

A team can keep its own fork of the file, or a mirror.
