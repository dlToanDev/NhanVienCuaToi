# Standard: database

- NOT NULL, UNIQUE, CHECK and foreign keys carry the invariants.
- Parameterised queries only.
- Expand, migrate, contract: never drop in the release that stops writing.
- Long backfills run in batches.
