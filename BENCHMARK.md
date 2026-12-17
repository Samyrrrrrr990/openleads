# OpenLeads live benchmark — v5.28.0 · 2026-12-17

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 92% of requested leads returned
- **Evidence-backed emails:** 70% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 4% of people failed the person-name check
- **Median time per query:** 43.9s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 6 | 4 | 0 | 6 | 0 | 43.9 |  |
| marketing agencies in Miami | 10 | 7 | 6 | 0 | 4 | 0 | 9.8 |  |
| law firms in London | 10 | 3 | 9 | 0 | 1 | 0 | 39.4 |  |
| accountants in Toronto | 10 | 4 | 9 | 0 | 1 | 0 | 22.2 |  |
| software companies in Berlin | 10 | 2 | 8 | 0 | 2 | 0 | 58.5 |  |
| gyms in Sydney | 10 | 3 | 10 | 0 | 0 | 0 | 49.6 |  |
| fintech founders | 10 | 8 | 3 | 0 | 7 | 1 | 15.7 |  |
| AI startup founders | 10 | 6 | 6 | 0 | 4 | 2 | 10.6 |  |
| rust developers in Berlin | 10 | 10 | 7 | 0 | 3 | 0 | 50.8 |  |
| machine learning researchers | 10 | 10 | 4 | 3 | 3 | 0 | 59.1 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 4.1 | sources ran out of results |
| real estate agents in Chicago | 9 | 3 | 9 | 0 | 0 | 0 | 44.5 | local: degraded — overpass.private.coffee: rejected: server error: its database is unavailable |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | local: degraded — overpass-api.de: timed out |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
