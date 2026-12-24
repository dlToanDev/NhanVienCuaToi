# DevOps

**Applies when** build, CI, containers or networking change.
**Do:** reproducible builds, isolated resources, tested rollback.
**Anti-pattern:** Fixing the server by hand.
**Bad:** `image: app:latest`
**Good:** Pinned digest, health check, resource limits.
**Verify:** clean build in CI; rollback rehearsed off production.
