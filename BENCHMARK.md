# OpenLeads live benchmark — v5.6.1 · 2026-11-29

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 82% of requested leads returned
- **Evidence-backed emails:** 67% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 3% of people failed the person-name check
- **Median time per query:** 50.4s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 7 | 7 | 0 | 3 | 0 | 50.9 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 59.5 |  |
| law firms in London | 1 | 1 | 1 | 0 | 0 | 0 | 66.8 | edgar: failed — www.sec.gov: HTTP 403 (rate-limited or forbidden) |
| accountants in Toronto | 2 | 0 | 2 | 0 | 0 | 0 | 50.7 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 47.0 |  |
| gyms in Sydney | 10 | 3 | 7 | 0 | 3 | 0 | 60.0 |  |
| fintech founders | 10 | 10 | 1 | 0 | 9 | 1 | 31.1 |  |
| AI startup founders | 10 | 7 | 5 | 0 | 5 | 1 | 43.2 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 52.1 |  |
| machine learning researchers | 10 | 10 | 3 | 3 | 4 | 0 | 35.5 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 4.5 | sources ran out of results |
| real estate agents in Chicago | 9 | 4 | 7 | 1 | 1 | 0 | 31.2 | local: degraded — overpass-api.de: HTTP 502 |
| plumbers in Denver | 10 | 1 | 9 | 0 | 1 | 0 | 50.4 |  |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
