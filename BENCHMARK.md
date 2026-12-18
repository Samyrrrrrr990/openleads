# OpenLeads live benchmark — v5.28.0 · 2026-12-18

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 90% of requested leads returned
- **Evidence-backed emails:** 47% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 0% of people failed the person-name check
- **Median time per query:** 16.1s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 5 | 5 | 0 | 5 | 0 | 48.3 |  |
| marketing agencies in Miami | 9 | 7 | 2 | 0 | 7 | 0 | 7.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| law firms in London | 10 | 5 | 5 | 0 | 5 | 0 | 18.3 |  |
| accountants in Toronto | 9 | 6 | 3 | 0 | 6 | 0 | 19.8 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 37.9 |  |
| gyms in Sydney | 10 | 6 | 4 | 0 | 6 | 0 | 20.0 |  |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 0 | 14.4 |  |
| AI startup founders | 10 | 6 | 4 | 1 | 5 | 0 | 16.1 |  |
| rust developers in Berlin | 10 | 10 | 6 | 0 | 4 | 0 | 3.9 |  |
| machine learning researchers | 10 | 10 | 0 | 0 | 10 | 0 | 14.1 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 1.4 | sources ran out of results |
| real estate agents in Chicago | 9 | 4 | 7 | 1 | 1 | 0 | 24.2 | local: degraded — overpass-api.de: HTTP 502 |
| plumbers in Denver | 7 | 3 | 4 | 0 | 3 | 0 | 16.1 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
