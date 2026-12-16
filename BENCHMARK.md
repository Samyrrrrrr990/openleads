# OpenLeads live benchmark — v5.28.0 · 2026-12-16

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 80% of requested leads returned
- **Evidence-backed emails:** 53% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 5% of people failed the person-name check
- **Median time per query:** 12.7s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 6 | 0 | 4 | 0 | 36.6 |  |
| marketing agencies in Miami | 9 | 7 | 2 | 0 | 7 | 0 | 12.7 | local: degraded — overpass-api.de: network error: [Errno 101] Network is unreachable |
| law firms in London | 4 | 0 | 4 | 0 | 0 | 0 | 53.2 | edgar: failed — www.sec.gov: HTTP 403 (rate-limited or forbidden) |
| accountants in Toronto | 5 | 0 | 5 | 0 | 0 | 0 | 11.5 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 2 | 8 | 0 | 2 | 0 | 17.5 |  |
| gyms in Sydney | 9 | 3 | 6 | 0 | 3 | 0 | 61.0 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 1 | 10.1 |  |
| AI startup founders | 10 | 6 | 4 | 0 | 6 | 2 | 5.6 |  |
| rust developers in Berlin | 10 | 10 | 6 | 0 | 4 | 0 | 2.7 |  |
| machine learning researchers | 10 | 10 | 0 | 0 | 10 | 0 | 11.0 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 1.6 | sources ran out of results |
| real estate agents in Chicago | 7 | 3 | 6 | 1 | 0 | 0 | 22.0 | local: degraded — overpass-api.de: network error: [Errno 101] Network is unreachable |
| plumbers in Denver | 7 | 3 | 4 | 0 | 3 | 0 | 14.8 | local: degraded — overpass-api.de: network error: [Errno 101] Network is unreachable |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
