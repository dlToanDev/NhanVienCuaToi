# Database

**Applies when** schema, queries or transactions change.
**Do:** put invariants in constraints; index real queries; plan the restore.
**Anti-pattern:** Checking uniqueness in code without a unique index.
**Bad:** Read balance, subtract in code, write back.
**Good:** One conditional UPDATE inside a transaction.
**Verify:** migrate and restore on a copy; EXPLAIN on realistic data.
