# v0.2.71

- Approved savings trend r1 integrated into existing six-month cashflow card: actual savings, savings rate, ordinary/temporary expenses, confirmed/provisional/current/missing distinctions.
- Reuses existing summary and month-end confirmation; no new settings keys, schema changes, reward changes, or user-data writes from analysis.
- Human QA approved r1. Candidate fef580ee037a44489390c6d3694cb7c2758e5f2b passed CI 47296825398 (93/93), savings actual IndexedDB 31/31 including explicit zero confirmation, stale proof invalidation, read-only, and old/new JSON round trip. Initial test-only dialog failure corrected.
- Release preparation changes version/cache references and QA provenance only. Release CI and production verification pending.
- Rollback: v0.2.70 main 4c8f4b9b3ed79b7d7c244c00bf7d32a334717010, schema 3 / DB version 2 unchanged.
