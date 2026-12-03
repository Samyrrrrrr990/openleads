# OpenLeads live benchmark — v5.23.1 · 2026-12-03

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 89% of requested leads returned
- **Evidence-backed emails:** 66% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 3% of people failed the person-name check
- **Median time per query:** 35.8s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 3 | 8 | 0 | 2 | 0 | 52.3 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 55.6 |  |
| law firms in London | 10 | 6 | 4 | 0 | 6 | 0 | 30.4 |  |
| accountants in Toronto | 3 | 0 | 3 | 0 | 0 | 0 | 11.6 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 1 | 9 | 0 | 1 | 0 | 60.0 |  |
| gyms in Sydney | 10 | 0 | 10 | 0 | 0 | 0 | 35.8 |  |
| fintech founders | 10 | 10 | 1 | 0 | 9 | 1 | 17.9 |  |
| AI startup founders | 10 | 9 | 5 | 0 | 5 | 1 | 9.5 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 51.7 |  |
| machine learning researchers | 10 | 10 | 3 | 3 | 4 | 0 | 39.7 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 5.1 | sources ran out of results |
| real estate agents in Chicago | 9 | 5 | 7 | 1 | 1 | 0 | 31.6 | local: degraded — overpass-api.de: HTTP 502 |
| plumbers in Denver | 10 | 3 | 7 | 0 | 3 | 0 | 41.9 |  |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
