# OpenLeads live benchmark — v6.0.1 · 2026-12-26

13 real queries, 10 leads asked for each, run against the live public sources (no mocks).

- **Queries with results:** 13/13
- **Fill rate:** 93% of requested leads returned
- **Evidence-backed emails:** 75% (published, server-confirmed, or built from a pattern seen at that domain)
- **Junk names:** 0% of people failed the person-name check
- **Median time per query:** 27.7s

| Query | Leads | People | Found | Pattern | Guessed | Junk | Seconds | Notes |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| dentists in Austin | 10 | 4 | 6 | 0 | 4 | 0 | 27.7 |  |
| marketing agencies in Miami | 10 | 7 | 6 | 0 | 4 | 0 | 11.2 |  |
| law firms in London | 10 | 3 | 10 | 0 | 0 | 0 | 27.9 |  |
| accountants in Toronto | 10 | 4 | 9 | 0 | 1 | 0 | 57.6 |  |
| software companies in Berlin | 10 | 3 | 7 | 0 | 3 | 0 | 35.6 |  |
| gyms in Sydney | 10 | 0 | 10 | 0 | 0 | 0 | 17.5 |  |
| fintech founders | 10 | 8 | 4 | 0 | 6 | 0 | 22.3 |  |
| AI startup founders | 10 | 7 | 7 | 0 | 3 | 0 | 10.8 |  |
| rust developers in Berlin | 10 | 10 | 8 | 0 | 2 | 0 | 42.4 |  |
| machine learning researchers | 10 | 10 | 4 | 4 | 2 | 0 | 46.3 |  |
| emails at stripe.com | 3 | 2 | 1 | 0 | 2 | 0 | 3.7 | sources ran out of results |
| real estate agents in Chicago | 10 | 4 | 10 | 0 | 0 | 0 | 26.9 |  |
| plumbers in Denver | 8 | 3 | 5 | 0 | 3 | 0 | 58.7 | sources ran out of results |

Reproduce: `openleads bench`. Numbers vary run to run because the sources are live.
