# OpenLeads live benchmark — v5.28.0 · 2026-12-19

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 93% of requested leads returned
- **Evidence-backed emails:** 51% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 0% of people failed the person-name check
- **Median time per query:** 34.5s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 6 | 0 | 4 | 0 | 34.5 |  |
| marketing agencies in Miami | 10 | 8 | 3 | 0 | 7 | 0 | 29.8 |  |
| law firms in London | 10 | 4 | 6 | 0 | 4 | 0 | 60.0 |  |
| accountants in Toronto | 10 | 6 | 4 | 0 | 6 | 0 | 25.8 |  |
| software companies in Berlin | 10 | 3 | 7 | 0 | 3 | 0 | 36.9 |  |
| gyms in Sydney | 10 | 0 | 10 | 0 | 0 | 0 | 44.6 |  |
| fintech founders | 10 | 8 | 3 | 0 | 7 | 0 | 19.0 |  |
| AI startup founders | 10 | 6 | 4 | 0 | 6 | 0 | 13.1 |  |
| rust developers in Berlin | 10 | 10 | 7 | 0 | 3 | 0 | 52.7 |  |
| machine learning researchers | 10 | 10 | 0 | 0 | 10 | 0 | 50.3 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 4.3 | sources ran out of results |
| real estate agents in Chicago | 10 | 5 | 6 | 0 | 4 | 0 | 33.1 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 60.0 | time budget reached |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
