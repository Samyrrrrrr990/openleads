# OpenLeads live benchmark — v5.28.0 · 2026-12-21

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 92% of requested leads returned
- **Evidence-backed emails:** 62% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 0% of people failed the person-name check
- **Median time per query:** 33.6s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 6 | 0 | 4 | 0 | 32.0 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 34.3 |  |
| law firms in London | 10 | 7 | 3 | 0 | 7 | 0 | 58.5 |  |
| accountants in Toronto | 8 | 6 | 5 | 0 | 3 | 0 | 57.2 | local: degraded — overpass.kumi.systems: rejected: server error: its database is unavailable |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 33.6 |  |
| gyms in Sydney | 10 | 1 | 9 | 0 | 1 | 0 | 29.9 |  |
| fintech founders | 10 | 8 | 4 | 0 | 6 | 0 | 22.6 |  |
| AI startup founders | 10 | 6 | 4 | 0 | 6 | 0 | 11.2 |  |
| rust developers in Berlin | 10 | 10 | 7 | 0 | 3 | 0 | 50.7 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 48.9 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 3.8 | sources ran out of results |
| real estate agents in Chicago | 10 | 3 | 10 | 0 | 0 | 0 | 28.8 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
