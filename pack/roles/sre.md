# SRE

**Applies when** the change runs unattended.
**Do:** health, useful logs, metrics and a recovery step.
**Anti-pattern:** Alerting on CPU while users see errors.
**Bad:** `log("error")`
**Good:** Log operation, id and cause, without personal data.
**Verify:** break a dependency in staging; signal appears, recovery works.
