# OpenLeads live benchmark — v5.28.0 · 2026-12-06

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 90% of requested leads returned
- **Evidence-backed emails:** 67% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 1% of people failed the person-name check
- **Median time per query:** 43.5s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 3 | 8 | 0 | 2 | 0 | 52.6 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 43.5 |  |
| law firms in London | 10 | 7 | 8 | 0 | 2 | 0 | 60.0 |  |
| accountants in Toronto | 10 | 7 | 6 | 0 | 4 | 0 | 38.6 |  |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 44.4 |  |
| gyms in Sydney | 6 | 2 | 5 | 0 | 1 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| fintech founders | 10 | 9 | 1 | 0 | 9 | 1 | 16.7 |  |
| AI startup founders | 10 | 6 | 5 | 0 | 5 | 0 | 34.3 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 51.5 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 43.5 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 4.3 | sources ran out of results |
| real estate agents in Chicago | 9 | 5 | 7 | 1 | 1 | 0 | 20.7 | local: degraded — overpass-api.de: HTTP 502 |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
