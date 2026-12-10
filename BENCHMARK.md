# OpenLeads live benchmark — v5.28.0 · 2026-12-10

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 89% of requested leads returned
- **Evidence-backed emails:** 67% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 4% of people failed the person-name check
- **Median time per query:** 36.4s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 9 | 4 | 6 | 0 | 3 | 0 | 36.4 | local: degraded — overpass-api.de: HTTP 502 |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 29.7 |  |
| law firms in London | 10 | 4 | 7 | 0 | 3 | 0 | 20.0 |  |
| accountants in Toronto | 8 | 2 | 7 | 0 | 1 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 31.6 |  |
| gyms in Sydney | 7 | 5 | 2 | 0 | 5 | 0 | 60.0 | local: timeout — overpass-api.de: HTTP 502 |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 1 | 15.7 |  |
| AI startup founders | 10 | 5 | 7 | 0 | 3 | 2 | 6.3 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 50.1 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 43.4 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 4.4 | sources ran out of results |
| real estate agents in Chicago | 10 | 7 | 9 | 1 | 0 | 0 | 39.9 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
