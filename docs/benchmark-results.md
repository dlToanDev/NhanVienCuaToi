# Benchmark results

## 2026-12-24: one pair after the two-command change

Same scenario files, model, host version and arms as below, nvc at `bf8f202`. One pair of `page-mapping`, chosen before the run because its earlier mean with nvc was closest to the overall mean.

| `page-mapping` | baseline, 3 earlier runs | baseline, new | full, 3 earlier runs | full, new |
|---|---|---|---|---|
| Score | 100 (corrected) | 100 | 100 (corrected) | 100 |
| Input tokens | 211,505 to 295,359, mean 249,780 | 248,121 | 273,444 to 394,231, mean 335,946 | **309,164** |
| Calls to the model | 9 to 12 | 10 | 9 to 12 | 12 |
| Context added during the run | 10,511 to 12,490 | 11,730 | 18,282 to 21,031 | 12,465 |

**The target of 220,000 input tokens was not reached.** 309,164 is inside the range of the earlier runs, so this pair does not prove a saving in total tokens. It does show that the context added during the run fell to about the level of the baseline, below all three earlier runs. The remaining gap of 61,043 tokens is two more calls and 1,058 tokens of installed instructions in every call.

Baseline alone needs about 248,000 on this scenario and 201,601 on average, so 220,000 on average means almost no overhead.

Changed after this pair and therefore not measured: the feature map is mentioned only where it exists, and a passing hook prints one line instead of its warnings.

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
