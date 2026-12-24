# OpenLeads live benchmark — v5.29.0 · 2026-12-24

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 84% of requested leads returned
- **Evidence-backed emails:** 72% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 0% of people failed the person-name check
- **Median time per query:** 39.7s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 2 | 8 | 0 | 2 | 0 | 47.6 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 25.9 |  |
| law firms in London | 4 | 1 | 3 | 0 | 1 | 0 | 40.1 | edgar: failed — www.sec.gov: HTTP 403 (rate-limited or forbidden) |
| accountants in Toronto | 4 | 0 | 4 | 0 | 0 | 0 | 12.3 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 1 | 9 | 0 | 1 | 0 | 60.0 |  |
| gyms in Sydney | 10 | 0 | 10 | 0 | 0 | 0 | 39.7 |  |
| fintech founders | 10 | 8 | 4 | 0 | 6 | 0 | 19.8 |  |
| AI startup founders | 10 | 7 | 7 | 0 | 3 | 0 | 35.5 |  |
| rust developers in Berlin | 10 | 10 | 7 | 0 | 3 | 0 | 52.0 |  |
| machine learning researchers | 10 | 10 | 4 | 4 | 2 | 0 | 49.6 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 4.7 | sources ran out of results |
| real estate agents in Chicago | 10 | 4 | 10 | 0 | 0 | 0 | 30.6 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | time budget reached |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
