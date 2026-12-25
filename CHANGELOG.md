# Changelog

## Unreleased

First development version: router, context loader, Codex adapter, installer, project map, feedback resolver, web inspector, gate runner, evidence report, memory and benchmark harness.

Governance: commit and branch rules, file size and clean code checks, debt baseline, git hooks, CI template. Claude Code adapter. Three git-based benchmark scenarios.

Two commands for a whole task: `nvc prepare` and `nvc verify`, with short output. `nvc verify` prints a short result by default (`--full` for the old report), refreshes the map when files came or went, and widens the task when it meets a new risk.

A commit title that names both a feature and a fix is now refused instead of warned about.

The pre-commit hook adds the updated project map to a commit that adds or deletes code files.

A step-by-step guide in Vietnamese with ready prompts, and setup instructions for an agent: `docs/huong-dan.md`, `docs/cai-dat-cho-ai.md`.

An advanced benchmark suite of eight git scenarios in `benchmarks/advanced`; the first suite is unchanged.
