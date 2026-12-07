# OpenLeads live benchmark — v5.28.0 · 2026-12-07

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 92% of requested leads returned
- **Evidence-backed emails:** 65% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 1% of people failed the person-name check
- **Median time per query:** 36.1s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 7 | 0 | 3 | 0 | 42.5 |  |
| marketing agencies in Miami | 10 | 7 | 6 | 0 | 4 | 0 | 30.5 |  |
| law firms in London | 9 | 6 | 4 | 0 | 5 | 0 | 60.0 | edgar: failed — www.sec.gov: HTTP 403 (rate-limited or forbidden) |
| accountants in Toronto | 10 | 4 | 9 | 0 | 1 | 0 | 26.8 |  |
| software companies in Berlin | 10 | 3 | 8 | 0 | 2 | 0 | 36.1 |  |
| gyms in Sydney | 9 | 3 | 6 | 0 | 3 | 0 | 60.0 | local: degraded — overpass-api.de: HTTP 502 |
| fintech founders | 10 | 9 | 1 | 0 | 9 | 1 | 15.6 |  |
| AI startup founders | 10 | 9 | 4 | 0 | 6 | 0 | 8.0 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 50.5 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 43.1 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 4.1 | sources ran out of results |
| real estate agents in Chicago | 9 | 5 | 7 | 1 | 1 | 0 | 29.6 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
