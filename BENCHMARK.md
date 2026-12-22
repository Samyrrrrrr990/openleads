# OpenLeads live benchmark — v5.29.0 · 2026-12-22

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 89% of requested leads returned
- **Evidence-backed emails:** 40% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 0% of people failed the person-name check
- **Median time per query:** 16.6s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 7 | 3 | 0 | 7 | 0 | 59.8 |  |
| marketing agencies in Miami | 9 | 7 | 2 | 0 | 7 | 0 | 21.6 | local: degraded — overpass-api.de: network error: [Errno 101] Network is unreachable |
| law firms in London | 10 | 9 | 1 | 0 | 9 | 0 | 53.6 |  |
| accountants in Toronto | 10 | 4 | 6 | 0 | 4 | 0 | 13.9 |  |
| software companies in Berlin | 10 | 3 | 7 | 0 | 3 | 0 | 27.8 |  |
| gyms in Sydney | 10 | 3 | 7 | 0 | 3 | 0 | 45.3 |  |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 0 | 5.3 |  |
| AI startup founders | 10 | 6 | 4 | 0 | 6 | 0 | 6.4 |  |
| rust developers in Berlin | 10 | 10 | 6 | 0 | 4 | 0 | 4.7 |  |
| machine learning researchers | 10 | 10 | 0 | 0 | 10 | 0 | 13.3 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 1.4 | sources ran out of results |
| real estate agents in Chicago | 7 | 3 | 4 | 0 | 3 | 0 | 21.9 | local: degraded — overpass-api.de: network error: [Errno 101] Network is unreachable |
| plumbers in Denver | 7 | 3 | 4 | 0 | 3 | 0 | 16.6 | local: degraded — overpass-api.de: network error: [Errno 101] Network is unreachable |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
