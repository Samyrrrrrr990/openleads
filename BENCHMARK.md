# OpenLeads live benchmark — v5.28.0 · 2026-12-04

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 92% of requested leads returned
- **Evidence-backed emails:** 67% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 1% of people failed the person-name check
- **Median time per query:** 49.9s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 3 | 8 | 0 | 2 | 0 | 48.0 |  |
| marketing agencies in Miami | 8 | 6 | 3 | 0 | 5 | 0 | 60.0 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |
| law firms in London | 10 | 7 | 7 | 0 | 3 | 0 | 60.0 |  |
| accountants in Toronto | 9 | 7 | 6 | 0 | 3 | 0 | 39.6 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 3 | 7 | 0 | 3 | 0 | 57.7 |  |
| gyms in Sydney | 10 | 1 | 9 | 0 | 1 | 0 | 60.0 |  |
| fintech founders | 10 | 9 | 1 | 0 | 9 | 1 | 17.1 |  |
| AI startup founders | 10 | 5 | 5 | 0 | 5 | 0 | 32.9 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 51.6 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 49.9 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 5.3 | sources ran out of results |
| real estate agents in Chicago | 10 | 4 | 10 | 0 | 0 | 0 | 40.9 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass-api.de: HTTP 502 |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
