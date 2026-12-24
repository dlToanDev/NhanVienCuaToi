# Benchmark results

## 2026-12-24: baseline and full, 18 runs

Claude Code 2.1.358 with claude-sonnet-5-6 on a subscription login. Three git scenarios, three runs per arm, nvc at `8805dd0`. Both arms had the written conventions in `CONTRIBUTING.md`; `full` added `nvc init --hooks`, a map and an approved test gate. One earlier pilot pair is not counted: it exposed a defect that was fixed before these runs.

| Mean per run | baseline | full |
|---|---|---|
| Score, as first graded | 96.59 | 96.90 |
| Score, after the grader correction | 99.69 | 100.00 |
| Runs that passed, first / corrected | 5 / 8 of 9 | 6 / 9 of 9 |
| Git checks | 37 of 39 | 39 of 39 |
| Input tokens, cache included | 201,601 | 350,476 (+74%) |
| Input tokens outside cache reads | 17,044 | 27,470 (+61%) |
| Output tokens | 4,748 | 6,678 (+41%) |
| Seconds | 36.3 | 50.8 (+40%) |

**Grader correction.** The check "the page offers the export" searched for `toCsv` in `.jsx` files. All six `page-mapping` runs called it through a helper in `csv.js` and were marked wrong. The check now follows the click handler, and also requires the button to be on the page. The six saved workspaces were graded again: only this check changed, in both arms alike.

**What this shows.** On these tasks nvc cost more tokens and time, and did not save any. The only measured benefit is commit format: one baseline run wrote `A(intent): ...` without brackets.

**What it does not show.** Nine short runs per arm are too few for small differences. Nothing here tests a project without written conventions, long sessions, or other models. Other programs were running on the machine, so the seconds are only indicative.
