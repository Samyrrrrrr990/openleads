# OpenLeads live benchmark — v6.0.1 · 2026-12-25

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 12/13
- **Fill rate:** 81% of requested leads returned
- **Evidence-backed emails:** 66% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 0% of people failed the person-name check
- **Median time per query:** 12.6s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 6 | 0 | 4 | 0 | 31.5 |  |
| marketing agencies in Miami | 10 | 7 | 6 | 0 | 4 | 0 | 12.6 |  |
| law firms in London | 10 | 1 | 9 | 0 | 1 | 0 | 13.8 |  |
| accountants in Toronto | 8 | 4 | 5 | 0 | 3 | 0 | 17.6 | local: degraded — overpass-api.de: HTTP 502 |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 25.6 |  |
| gyms in Sydney | 10 | 2 | 8 | 0 | 2 | 0 | 41.4 |  |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 0 | 4.7 |  |
| AI startup founders | 10 | 7 | 3 | 0 | 7 | 0 | 7.7 |  |
| rust developers in Berlin | 10 | 10 | 6 | 0 | 4 | 0 | 3.7 |  |
| machine learning researchers | 0 | 0 | 0 | 0 | 0 | 0 | 16.3 | openalex: failed — api.openalex.org: HTTP 429 (rate-limited) |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 1.0 | sources ran out of results |
| real estate agents in Chicago | 9 | 4 | 7 | 1 | 1 | 0 | 12.1 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| plumbers in Denver | 5 | 0 | 5 | 0 | 0 | 0 | 5.2 | sources ran out of results |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
