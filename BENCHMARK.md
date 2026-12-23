# OpenLeads live benchmark — v5.29.0 · 2026-12-23

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 90% of requested leads returned
- **Evidence-backed emails:** 68% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 0% of people failed the person-name check
- **Median time per query:** 47.4s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 6 | 0 | 4 | 0 | 30.4 |  |
| marketing agencies in Miami | 10 | 7 | 6 | 0 | 4 | 0 | 22.1 |  |
| law firms in London | 7 | 4 | 3 | 0 | 4 | 0 | 60.0 | edgar: failed — www.sec.gov: HTTP 403 (rate-limited or forbidden) |
| accountants in Toronto | 9 | 5 | 8 | 0 | 1 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 1 | 9 | 0 | 1 | 0 | 60.0 |  |
| gyms in Sydney | 10 | 4 | 6 | 0 | 4 | 0 | 55.0 |  |
| fintech founders | 10 | 8 | 4 | 0 | 6 | 0 | 23.5 |  |
| AI startup founders | 10 | 6 | 6 | 0 | 4 | 0 | 33.6 |  |
| rust developers in Berlin | 10 | 10 | 7 | 0 | 3 | 0 | 50.3 |  |
| machine learning researchers | 10 | 10 | 4 | 4 | 2 | 0 | 47.4 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 3.9 | sources ran out of results |
| real estate agents in Chicago | 10 | 6 | 10 | 0 | 0 | 0 | 23.0 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
