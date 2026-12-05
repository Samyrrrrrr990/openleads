# OpenLeads live benchmark — v5.28.0 · 2026-12-05

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 92% of requested leads returned
- **Evidence-backed emails:** 68% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 1% of people failed the person-name check
- **Median time per query:** 42.4s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 5 | 8 | 0 | 2 | 0 | 54.1 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 25.1 |  |
| law firms in London | 10 | 7 | 7 | 1 | 2 | 0 | 42.0 |  |
| accountants in Toronto | 8 | 5 | 4 | 0 | 4 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 1 | 9 | 0 | 1 | 0 | 42.7 |  |
| gyms in Sydney | 10 | 4 | 10 | 0 | 0 | 0 | 54.0 |  |
| fintech founders | 10 | 9 | 1 | 0 | 9 | 1 | 16.2 |  |
| AI startup founders | 10 | 6 | 4 | 0 | 6 | 0 | 31.5 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 51.5 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 40.0 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 5.0 | sources ran out of results |
| real estate agents in Chicago | 10 | 7 | 9 | 1 | 0 | 0 | 42.4 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
