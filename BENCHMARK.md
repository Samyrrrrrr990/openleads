# OpenLeads live benchmark — v5.28.0 · 2026-12-12

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 91% of requested leads returned
- **Evidence-backed emails:** 44% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 1% of people failed the person-name check
- **Median time per query:** 11.3s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 6 | 0 | 4 | 0 | 60.6 |  |
| marketing agencies in Miami | 9 | 7 | 2 | 0 | 7 | 0 | 7.6 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| law firms in London | 10 | 6 | 4 | 0 | 6 | 0 | 20.9 |  |
| accountants in Toronto | 8 | 6 | 2 | 0 | 6 | 0 | 4.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 3 | 7 | 0 | 3 | 0 | 13.6 |  |
| gyms in Sydney | 10 | 4 | 6 | 0 | 4 | 0 | 12.8 |  |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 1 | 9.7 |  |
| AI startup founders | 10 | 8 | 2 | 0 | 8 | 0 | 8.4 |  |
| rust developers in Berlin | 10 | 10 | 7 | 0 | 3 | 0 | 2.0 |  |
| machine learning researchers | 10 | 10 | 0 | 0 | 10 | 0 | 11.3 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 1.7 | sources ran out of results |
| real estate agents in Chicago | 10 | 4 | 6 | 0 | 4 | 0 | 29.9 |  |
| plumbers in Denver | 7 | 3 | 4 | 0 | 3 | 0 | 25.4 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
