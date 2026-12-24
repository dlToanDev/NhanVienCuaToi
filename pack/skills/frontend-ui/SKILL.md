---
name: frontend-ui
description: Change UI without breaking layout or access
triggers: ["component","css","layout"]
exclusions: ["API-only work"]
prerequisites: the component path
outputs: edited component, checked at two widths
checks: role/name locator works at mobile and desktop
---
# frontend-ui

1. Reuse existing tokens and components.
2. Check 390 and 1440 px, keyboard focus, and long Vietnamese labels.
3. If a control does not respond, check what covers it before touching its handler.
4. A good screenshot does not prove the logic works: click it.
