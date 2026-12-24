# Governance: clean code

- Function: aim for 30 lines, limit 60; at most 4 parameters, 3 levels of nesting.
- Remove unused imports, dead code and debug output that you introduced.
- Reuse before copying. Share only what changes together.
- No blanket `noqa`, `eslint-disable`, `@ts-ignore`: fix the cause or name the rule and why.
