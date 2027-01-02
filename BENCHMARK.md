# OpenLeads live benchmark — v6.0.1 · 2027-01-02

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 83% of requested leads returned
- **Evidence-backed emails:** 45% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 0% of people failed the person-name check
- **Median time per query:** 9.4s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 7 | 3 | 4 | 0 | 3 | 0 | 61.1 | local: degraded — overpass-api.de: network error: [Errno 101] Network is unreachable |
| marketing agencies in Miami | 10 | 8 | 2 | 0 | 8 | 0 | 6.9 |  |
| law firms in London | 10 | 6 | 4 | 0 | 6 | 0 | 5.7 |  |
| accountants in Toronto | 8 | 6 | 5 | 0 | 3 | 0 | 22.7 | local: degraded — overpass→nominatim (all mirrors paused after recent failures) |
| software companies in Berlin | 10 | 2 | 8 | 0 | 2 | 0 | 29.2 |  |
| gyms in Sydney | 10 | 3 | 7 | 0 | 3 | 0 | 27.6 |  |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 0 | 9.4 |  |
| AI startup founders | 10 | 7 | 3 | 0 | 7 | 0 | 3.7 |  |
| rust developers in Berlin | 10 | 10 | 6 | 0 | 4 | 0 | 3.0 |  |
| machine learning researchers | 10 | 10 | 0 | 0 | 10 | 0 | 2.8 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 1.0 | sources ran out of results |
| real estate agents in Chicago | 6 | 3 | 3 | 0 | 3 | 0 | 22.6 | local: degraded — overpass.private.coffee: HTTP 504 (gateway timeout) |
| plumbers in Denver | 4 | 0 | 4 | 0 | 0 | 0 | 12.0 | local: degraded — overpass-api.de: network error: [Errno 101] Network is unreachable |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
