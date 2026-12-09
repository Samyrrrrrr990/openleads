# OpenLeads live benchmark — v5.28.0 · 2026-12-09

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 90% of requested leads returned
- **Evidence-backed emails:** 68% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 4% of people failed the person-name check
- **Median time per query:** 39.1s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 2 | 8 | 0 | 2 | 0 | 39.1 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 30.5 |  |
| law firms in London | 10 | 1 | 9 | 0 | 1 | 0 | 45.6 |  |
| accountants in Toronto | 10 | 8 | 5 | 0 | 5 | 0 | 60.0 |  |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 20.2 |  |
| gyms in Sydney | 5 | 0 | 5 | 0 | 0 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| fintech founders | 10 | 10 | 1 | 0 | 9 | 1 | 15.2 |  |
| AI startup founders | 10 | 9 | 4 | 0 | 6 | 2 | 7.3 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 50.4 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 43.0 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 4.3 | sources ran out of results |
| real estate agents in Chicago | 10 | 6 | 9 | 1 | 0 | 0 | 30.4 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
