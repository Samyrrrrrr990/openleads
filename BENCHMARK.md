# OpenLeads live benchmark — v5.28.0 · 2026-12-16

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 92% of requested leads returned
- **Evidence-backed emails:** 70% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 3% of people failed the person-name check
- **Median time per query:** 30.8s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 9 | 4 | 7 | 0 | 2 | 0 | 43.2 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 28.8 |  |
| law firms in London | 10 | 6 | 8 | 0 | 2 | 0 | 51.6 |  |
| accountants in Toronto | 10 | 7 | 6 | 0 | 4 | 0 | 38.8 |  |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 21.8 |  |
| gyms in Sydney | 10 | 2 | 10 | 0 | 0 | 0 | 30.8 |  |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 1 | 16.5 |  |
| AI startup founders | 10 | 7 | 8 | 0 | 2 | 1 | 12.2 |  |
| rust developers in Berlin | 10 | 10 | 7 | 0 | 3 | 0 | 51.4 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 40.0 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 4.7 | sources ran out of results |
| real estate agents in Chicago | 10 | 5 | 9 | 1 | 0 | 0 | 21.8 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
