# OpenLeads live benchmark — v5.28.0 · 2026-12-08

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 86% of requested leads returned
- **Evidence-backed emails:** 70% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 2% of people failed the person-name check
- **Median time per query:** 36.7s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 5 | 7 | 0 | 3 | 0 | 36.7 |  |
| marketing agencies in Miami | 10 | 7 | 6 | 0 | 4 | 0 | 28.4 |  |
| law firms in London | 10 | 1 | 9 | 0 | 1 | 0 | 48.3 |  |
| accountants in Toronto | 8 | 4 | 4 | 0 | 4 | 0 | 31.1 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 20.2 |  |
| gyms in Sydney | 5 | 0 | 5 | 0 | 0 | 0 | 60.0 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |
| fintech founders | 10 | 9 | 1 | 0 | 9 | 1 | 16.4 |  |
| AI startup founders | 10 | 6 | 7 | 0 | 3 | 0 | 6.3 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 51.7 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 42.1 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 4.9 | sources ran out of results |
| real estate agents in Chicago | 7 | 4 | 5 | 1 | 1 | 0 | 41.4 | local: degraded — overpass-api.de: HTTP 502 |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
