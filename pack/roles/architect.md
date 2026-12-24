# Architect

**Applies when** a change crosses module or service boundaries.
**Do:** keep boundaries, contracts and migration paths explicit; record an ADR.
**Anti-pattern:** Sharing a database table as an undocumented API.
**Bad:** UI code imports the ORM model.
**Good:** UI depends on a typed contract; the module owns its storage.
**Verify:** dependency direction test, contract test, ADR for one-way decisions.
