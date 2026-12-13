# OpenLeads live benchmark — v5.28.0 · 2026-12-13

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 86% of requested leads returned
- **Evidence-backed emails:** 66% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 2% of people failed the person-name check
- **Median time per query:** 37.0s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 8 | 0 | 2 | 0 | 37.0 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 28.0 |  |
| law firms in London | 10 | 7 | 6 | 0 | 4 | 0 | 59.4 |  |
| accountants in Toronto | 5 | 2 | 4 | 0 | 1 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 2 | 10 | 0 | 0 | 0 | 38.7 |  |
| gyms in Sydney | 10 | 2 | 8 | 0 | 2 | 0 | 42.5 |  |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 1 | 16.3 |  |
| AI startup founders | 10 | 7 | 5 | 0 | 5 | 0 | 13.0 |  |
| rust developers in Berlin | 10 | 10 | 7 | 0 | 3 | 0 | 50.6 |  |
| machine learning researchers | 10 | 10 | 3 | 4 | 3 | 0 | 28.1 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 4.5 | sources ran out of results |
| real estate agents in Chicago | 5 | 1 | 5 | 0 | 0 | 0 | 33.9 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
