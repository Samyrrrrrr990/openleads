# Unmask a cold email

You got a cold email. `openleads unmask` says which tool sent it, whether it tells them when you
open it, what gives it away, and how to get off the list.

```text
$ openleads unmask message.eml

  From        Jordan Reyes <jordan@getharborline.example>
  Sent with   GMass, a cold email tool
              its links go through x.gmtrack.net
  Tracking    tells them when you open it (hidden image on x.gmtrack.net)
  Tells       The subject starts with "Re:", but it isn't a reply to anything.
              A template field was left unfilled: {{first_name}}
  Get out     no way to unsubscribe was found
```

(An invented email. The tracking host is GMass's real one.)

Or [paste it in your browser](https://samyrrrrrr990.github.io/openleads/unmask/). The page reads
it there and never uploads it.

## Get the message with its headers

| Mail app | How |
|---|---|
| Gmail | open the message, the three dots, Download message |
| Outlook | open the message, Save as |
| Apple Mail | File, Save As, Raw Message Source |

```bash
openleads unmask message.eml
pbpaste | openleads unmask -          # from the clipboard on a Mac
openleads unmask message.eml --ask    # a reply asking where they got your address
```

## How it knows

Cold email tools send links through their own servers and add an invisible image that loads when
you open the message. Those addresses name the tool, and so do some headers. Many tools let the
sender hide this behind their own subdomain, like `go.acme.com`. That subdomain has to point at
the vendor in public DNS, so OpenLeads looks up where it points.

The list is
[`openleads/senders.json`](https://github.com/Samyrrrrrr990/openleads/blob/main/openleads/senders.json),
with a source for each tool. When a match rests on something the vendor doesn't document, the
output says "probably".

## What it sends out

It never opens a link or loads an image from the email: that is what a tracker waits for. It asks
a public DNS resolver where the links' domains point, and rdap.org when the sending domain was
registered. Your address isn't in either. `--offline` skips both.

## What it can't tell you

Which database had your address. An email doesn't carry that. The output lists the big ones that
take removals, and `--ask` writes the question for you to send. In Europe and the UK, they have to
answer it.

See also [where your own email is public](./exposed.md).
