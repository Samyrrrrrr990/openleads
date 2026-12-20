# OpenLeads live benchmark — v5.28.0 · 2026-12-20

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 92% of requested leads returned
- **Evidence-backed emails:** 64% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 0% of people failed the person-name check
- **Median time per query:** 51.7s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 6 | 0 | 4 | 0 | 29.0 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 54.1 |  |
| law firms in London | 10 | 6 | 6 | 0 | 4 | 0 | 58.6 |  |
| accountants in Toronto | 8 | 2 | 6 | 0 | 2 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 3 | 7 | 0 | 3 | 0 | 60.0 |  |
| gyms in Sydney | 10 | 3 | 10 | 0 | 0 | 0 | 51.7 |  |
| fintech founders | 10 | 8 | 4 | 0 | 6 | 0 | 19.7 |  |
| AI startup founders | 10 | 6 | 4 | 0 | 6 | 0 | 12.9 |  |
| rust developers in Berlin | 10 | 10 | 7 | 0 | 3 | 0 | 51.1 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 43.5 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 4.4 | sources ran out of results |
| real estate agents in Chicago | 10 | 3 | 10 | 0 | 0 | 0 | 57.9 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass-api.de: network error: [Errno 101] Network is unreachable |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
