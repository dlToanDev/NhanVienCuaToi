---
brief: stage only files of one reason; two reasons are two commits; keep the branch strategy; push only when asked; never skip hooks
---
# Governance: commit, branch, push

1. `git status` and the full diff. Stage only files of this one reason; leave other work alone.
2. `nvc lint --staged`, then the project's tests.
3. Title `[A|U|F|D|R](scope): purpose`: English, imperative, 72 characters or fewer. Two reasons: two commits. Body: why and impact, if not obvious.
4. A revert is a new commit: `This reverts commit <sha>.`
5. Follow the existing branch strategy. `nvc branch suggest` gives a name; do not add `develop` or change the workflow.
6. Push only when asked, after checking branch and remote. Never merge, force push, delete branches, amend or rebase published commits, or skip hooks.
