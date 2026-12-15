# OpenLeads live benchmark — v5.28.0 · 2026-12-15

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 87% of requested leads returned
- **Evidence-backed emails:** 64% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 3% of people failed the person-name check
- **Median time per query:** 40.5s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 6 | 0 | 4 | 0 | 27.4 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 40.9 |  |
| law firms in London | 10 | 6 | 10 | 0 | 0 | 0 | 43.7 |  |
| accountants in Toronto | 10 | 6 | 7 | 0 | 3 | 0 | 16.4 |  |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 60.0 |  |
| gyms in Sydney | 10 | 3 | 7 | 0 | 3 | 0 | 54.4 |  |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 1 | 18.0 |  |
| AI startup founders | 10 | 7 | 5 | 0 | 5 | 1 | 10.9 |  |
| rust developers in Berlin | 10 | 10 | 7 | 0 | 3 | 0 | 52.8 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 40.5 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 5.0 | sources ran out of results |
| real estate agents in Chicago | 2 | 0 | 2 | 0 | 0 | 0 | 22.0 | local: degraded — overpass-api.de: HTTP 502 |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
