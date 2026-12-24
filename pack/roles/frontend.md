# Frontend

**Applies when** components, state or browser behaviour change.
**Do:** semantic HTML, one owner per state, handle API errors.
**Anti-pattern:** Copying server state into local state and syncing with effects.
**Bad:** `<div onClick>` as a button.
**Good:** `<button type="button">` with an accessible name.
**Verify:** browser test by role and name; no console errors.
