# OpenLeads live benchmark — v5.28.0 · 2026-12-11

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 85% of requested leads returned
- **Evidence-backed emails:** 66% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 1% of people failed the person-name check
- **Median time per query:** 40.3s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 7 | 4 | 3 | 0 | 4 | 0 | 37.5 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 41.7 |  |
| law firms in London | 10 | 9 | 3 | 1 | 6 | 0 | 30.9 |  |
| accountants in Toronto | 5 | 4 | 4 | 0 | 1 | 0 | 60.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 0 | 10 | 0 | 0 | 0 | 23.5 |  |
| gyms in Sydney | 7 | 0 | 7 | 0 | 0 | 0 | 60.0 | local: degraded — overpass-api.de: timed out |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 1 | 17.0 |  |
| AI startup founders | 10 | 6 | 6 | 0 | 4 | 0 | 15.4 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 52.0 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 48.8 |  |
| emails at stripe.com | 4 | 3 | 2 | 2 | 0 | 0 | 5.3 | sources ran out of results |
| real estate agents in Chicago | 10 | 6 | 9 | 1 | 0 | 0 | 40.3 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
