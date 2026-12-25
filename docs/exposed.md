# Where your email is public

Lead finders don't hack anything. They read commits, key servers and contact pages, and OpenLeads
is one of them. `openleads exposed` looks in those places for one address, yours, and says how to
close each one.

```bash
openleads exposed                      # the address git signs your commits with
openleads exposed you@acme.com
openleads exposed you@acme.com --github yourname
```

| Place | What it checks |
|---|---|
| GitHub commits | public commits written with the address |
| GitHub profile and signing key | the email on your profile, and inside the key GitHub serves for you |
| Gravatar | whether the address leads to a public profile |
| Key servers | keys.openpgp.org and keyserver.ubuntu.com |
| Hacker News | posts and comments that spell it out |
| Your own website | your home, contact and team pages, and security.txt |

Each find comes with a link and the setting that closes it. "Clear" means the place answered and
didn't have it. A place that didn't answer is listed with a question mark, not as clear.

## The usual one

For developers it's nearly always commits. In GitHub, open Settings, then Emails, and turn on
**Keep my email addresses private** and **Block command line pushes that expose my email**. Then:

```bash
git config --global user.email "ID+you@users.noreply.github.com"
```

with the address GitHub shows there. This covers new commits. Old ones keep the address unless
you rewrite their history.

## What it sends out

To look an address up, it has to send it: to GitHub, Gravatar, the two key servers and Hacker
News search. The command says so before it starts. The result stays on your computer. It's built for
your own address, so it isn't offered to AI assistants as a tool.
