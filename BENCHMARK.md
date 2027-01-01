# OpenLeads live benchmark — v6.0.1 · 2027-01-01

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 12/13
- **Fill rate:** 82% of requested leads returned
- **Evidence-backed emails:** 61% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 0% of people failed the person-name check
- **Median time per query:** 11.3s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 6 | 0 | 4 | 0 | 36.2 |  |
| marketing agencies in Miami | 10 | 7 | 6 | 0 | 4 | 0 | 8.4 |  |
| law firms in London | 10 | 2 | 8 | 0 | 2 | 0 | 16.2 |  |
| accountants in Toronto | 10 | 6 | 7 | 0 | 3 | 0 | 33.2 |  |
| software companies in Berlin | 10 | 2 | 8 | 0 | 2 | 0 | 21.1 |  |
| gyms in Sydney | 10 | 5 | 5 | 0 | 5 | 0 | 11.3 |  |
| fintech founders | 10 | 8 | 2 | 0 | 8 | 0 | 10.4 |  |
| AI startup founders | 10 | 7 | 3 | 0 | 7 | 0 | 8.1 |  |
| rust developers in Berlin | 10 | 10 | 6 | 0 | 4 | 0 | 3.7 |  |
| machine learning researchers | 0 | 0 | 0 | 0 | 0 | 0 | 16.2 | openalex: failed — api.openalex.org: HTTP 429 (rate-limited) |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 0.9 | sources ran out of results |
| real estate agents in Chicago | 9 | 4 | 7 | 1 | 1 | 0 | 23.8 | local: degraded — overpass-api.de: network error: [Errno 101] Network is unreachable |
| plumbers in Denver | 5 | 0 | 5 | 0 | 0 | 0 | 7.0 | local: degraded — overpass-api.de: network error: [Errno 101] Network is unreachable |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
