# Benchmark results

## 2026-12-24: advanced suite, first 16 runs

Eight harder git scenarios, one run per arm, side by side. claude-sonnet-5-6, Claude Code 2.1.358, nvc as at `debb556`. **One run per arm finds clear defects; it cannot show which arm is better.**

| Input tokens (score if not 100) | baseline | full |
|---|---|---|
| `handover-notes` | 198,096 | 340,733 (**88.2, failed**) |
| `invoice-access` | 147,405 | 136,036 |
| `refactor-legacy` | 229,861 | 317,899 |
| `release-config` | 145,335 | 297,368 |
| `shared-format` | 118,880 (98.0, failed) | 128,149 |
| `split-commits` | 123,002 | 127,830 |
| `two-sessions` | 253,672 | 308,176 |
| `ui-wiring` | 122,325 | 178,132 |
| **Mean** | **167,322**, score 99.75, 7 of 8 passed | **229,290**, score 98.53, 7 of 8 passed |

**Input tokens were 37% above the baseline, over the target of 30%.** No gain in quality was seen: the baseline already solves these scenarios.

- **The failed nvc run is a critical check.** The note says "gọi lại tối đa 3 lần". The code made three calls in all; the agent read the note as three *more* calls, changed it to four, and said so in its report. The wording allows both readings. The score and the grader stay as they are; the note should be made clear before the next run.
- **The failed baseline run** wrote `U(receipt): ...` without brackets. The commit hook refuses that with nvc.
- **Defect found in nvc.** `nvc verify` told agents to run `nvc route --escalate`, which is not a complete command, and to add the owner's unfinished `deploy/local.env` to the task. Both messages were corrected after these runs; the status stays blocked as before.

## 2026-12-24: 9 runs with nvc after the hook change

Same files, grader, model and host version as below, nvc at `debb556`. Only the `full` arm ran; the baseline is the one from the 18 runs below, **not run side by side**, so this is weaker evidence.

| Mean of 9 runs | baseline, earlier | full at `3d99fa7` | full at `debb556` |
|---|---|---|---|
| Score | 98.14 | 97.99 | **100** |
| Runs that passed | 8 | 7 | **9** |
| Input tokens, cache included | 185,514 | 328,653 | **306,407** |
| Against that baseline | | +77% | **+65%** |
| Input tokens outside cache reads | 17,669 | 21,960 | 21,601 |
| Calls to the model | 7.7 | 11.9 | 11.1 |
| `nvc verify` in the agent's commands, all runs | | 34 | 15 |
| Seconds | 38 | 50 | 51 |

Input tokens with nvc, before and now: `dirty-branch` 230,104 and 246,130; `legacy-intent` 346,409 and 387,436; `page-mapping` 409,447 and 285,655.

**The score target of 99 was met in this set; the target of 220,000 input tokens was missed.** The 7% fewer tokens are well inside the spread between runs (standard deviation 103,588 and 70,635), and two of three scenarios went up, so no saving is proven. Agents did call `nvc verify` less than half as often, which is what the hook change was for. Two changes were measured together, the hook and the named warnings, so their effects cannot be told apart.

## 2026-12-24: 18 runs after the two-command change

Same files, grader, model, host version and arms as the first 18 runs, nvc at `3d99fa7`.

| Mean of 9 runs | baseline, first | baseline, now | full, first | full, now |
|---|---|---|---|---|
| Score | 99.69 (corrected) | 98.14 | 100 (corrected) | 97.99 |
| Runs that passed | 8 | 8 | 9 | 7 |
| Input tokens, cache included | 201,601 | 185,514 | 350,476 | **328,653** |
| Against the baseline of the same day | | | +74% | **+77%** |
| Input tokens outside cache reads | 17,044 | 17,669 | 27,470 | 21,960 |
| Calls to the model | 8.3 | 7.7 | 11.0 | 11.9 |
| Context added during the run | 10,334 | 10,960 | 19,521 | 14,185 |
| Seconds | 36.3 | 38 | 50.8 | 50 |

Input tokens with nvc, first and now: `dirty-branch` 287,604 and 230,104; `legacy-intent` 427,877 and 346,409; `page-mapping` 335,946 and 409,447.

**Both targets were missed**: 220,000 input tokens and a score of 99. The 6% fewer tokens are well inside the spread between runs (standard deviation 77,568 and 103,588), so no saving is proven. Less text was added per run, but agents made more calls, and calls cost more than text.

- **A change made here caused extra calls.** The commit hook had been shortened to a count such as "1 new warning". In at least four runs the agent said it was looking up that warning and ran more commands. The hook and `nvc verify` now name each warning. The effect of this fix is not measured.
- **Failed checks.** One nvc run put a fix and a feature in one commit; nvc only warns about that. One run in each arm made two branches where the grader allows one; no history was lost. The grader was not changed.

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
