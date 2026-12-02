# OpenLeads live benchmark — v5.6.2 · 2026-12-02

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 94% of requested leads returned
- **Evidence-backed emails:** 71% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 2% of people failed the person-name check
- **Median time per query:** 51.6s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 3 | 7 | 0 | 3 | 0 | 58.0 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 53.9 |  |
| law firms in London | 10 | 7 | 6 | 0 | 4 | 0 | 57.5 |  |
| accountants in Toronto | 9 | 5 | 8 | 0 | 1 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 60.0 |  |
| gyms in Sydney | 10 | 0 | 10 | 0 | 0 | 0 | 50.8 |  |
| fintech founders | 10 | 9 | 2 | 0 | 8 | 1 | 31.8 |  |
| AI startup founders | 10 | 5 | 7 | 0 | 3 | 0 | 17.2 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 51.6 |  |
| machine learning researchers | 10 | 10 | 3 | 3 | 4 | 0 | 31.7 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 4.6 | sources ran out of results |
| real estate agents in Chicago | 9 | 4 | 8 | 1 | 0 | 0 | 33.1 | local: degraded — overpass-api.de: HTTP 502 |
| plumbers in Denver | 10 | 3 | 7 | 0 | 3 | 0 | 57.2 |  |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
