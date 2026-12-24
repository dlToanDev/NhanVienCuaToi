---
brief: deny by default; secrets only from the environment or a vault; every permission rule has a test that is refused
---
# Standard: security

- Deny by default.
- Secrets come from the environment or a vault, never the repository or logs.
- Pin dependencies and review lockfile changes.
- Every permission rule has a test that is refused.

Further reading: OWASP ASVS, NIST SSDF. No compliance is implied.
