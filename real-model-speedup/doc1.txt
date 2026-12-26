# How the Ammerland app was built: a single-case study

2026-12-25, first public draft. Two test suites were still running when this was written. The author (Claude) is also one of the models being measured.

## Short answer

- A working Android app went from first commit to installed build in about 66 hours of calendar time (Dec 22 13:05 to Dec 25 06:44).
- The delegation worked for output. The separate hidden-test process mostly didn't get closed: before today, **1 of 7 suites had a passing record**.
- Re-running the failures with controls shows most are tests that the product outgrew, not broken features. Two suites are still open (see below).

## Questions

1. What was built, by which agents, at what token cost?
2. Did the independent checks run, and what do they say about the installed build?
3. Where could the owner's process be better?

## Method

| Step | Source | Script |
|---|---|---|
| Commits, lines, surviving lines | git history of the installed commit `480a811`, `git blame` | `scripts/extract.py` |
| Agents, tokens, tool calls, errors | Claude Code transcripts, usage counted once per API message | `scripts/extract.py` |
| Hidden tests | vault receipts, plus re-runs today against `480a811` | `vault.py` |
| Controls | the same suite against an older commit with a recorded score | `vault.py` |
| Owner prompts | 108 human-typed messages, hand-coded | `scripts/code_prompts.py` |

Vendor code, generated files and binary assets are excluded from line counts.

## Results

### Output
- 182 non-merge commits: Sonnet 5.6 wrote 97, Opus 5.6 84, 1 had no model trailer.
- Surviving code lines in the installed build: Opus 26,530, Sonnet 17,766, unattributed 84.

### Agents
| Role (from the task title) | Agents | Output tokens (M) | Cache reads (M) | Tool calls | Tool error rate | Commit commands |
|---|---|---|---|---|---|---|
| build / other | 49 | 5.41 | 638 | 5527 | 3.3% | 147 |
| fix | 5 | 0.26 | 48 | 304 | 5.6% | 18 |
| judge / review | 17 | 0.18 | 16 | 467 | 1.9% | 4 |
| test writing | 4 | 0.47 | 77 | 560 | 3.9% | 0 |
| orchestrator | 2 | 1.05 | 450 | 2024 | 2.4% | 31 |

| Model (delegated agents only) | Agents | Output tokens (M) | Tool calls | Tool error rate |
|---|---|---|---|---|
| Opus 5.6 | 21 | 3.35 | 3091 | 3.0% |
| Sonnet 5.6 | 53 | 2.93 | 3742 | 3.6% |
| Haiku 5.5 | 1 | 0.03 | 25 | 4.0% |

The models got different jobs, so these tables **do not rank them**.

### Hidden tests
| Suite | Last record before today | Today, installed build | Control | Reading |
|---|---|---|---|---|
| spell-tile | 41/41 pass | 5/41 | 41/41 on old commit | Test looked for a home tile that the room redesign replaced. With only that entry point changed: **41/41** |
| family-space | 25/26 | 7/26 | 25/26 on old commit | The sharing rule was deliberately changed (documented Dec 24); old endpoint removed. The Christmas build has no internet permission |
| channel-v2 | never run | 0 pass, 55 errors | none | Test adapter was never connected to the code. Measures nothing yet |
| hide-v1-tonight | never run | crashed | none | Runner config file is empty |
| games-v2 | 100/110, fail | no result | none | Timed out at 15 min; an uncapped rerun stalled and was stopped at 25 min |
| ammerland-v1 | never run | timed out at 15 min | none | Not rerun. No result |
| hide-v1 | never run | timed out at 15 min | none | No result |

The builders' own tests passed (570 of 570). Those were written by the builders, so they aren't independent evidence.

### Owner prompts (108)
| Category | Count |
|---|---|
| Running the agents (kick, refill, poll, route) | 35 |
| Device, access, permission, install | 26 |
| New feature or scope | 19 |
| Status check | 17 |
| Quality bar, restating intent | 11 |

## Process review

What the record supports, in order of how much it matters:

1. **Make "done" mechanical.** A written rule already said a build is done only when the hidden suite passes. It wasn't enforced. Fix: the install script refuses unless a passing receipt exists for that exact commit, or the owner types an override.
2. **Check the test can run before the build starts.** Unconnected adapters and an empty config went unnoticed. Fix: each suite must execute once, and fail for the right reason, at registration.
3. **Retire tests when a rule changes.** The sharing rule and the room redesign each left a suite red for reasons that weren't bugs. Red that means nothing hides red that does.
4. **Take the owner out of the message loop.** 35 of 108 prompts (32%) were kicking, refilling or polling agents. One queue file that workers read on a schedule removes most of that.
5. **Check the device connection once, up front.** 26 prompts (24%) were cables, permissions, PINs and installs. A preflight checklist covers most.
6. **Freeze scope with a time.** 19 prompts added features, including on the night before delivery.
7. **Keep what worked:** the owner restated the quality bar plainly (11 messages). Whether that changed results isn't measured.

Items 4 to 6 are counts of messages, not measured minutes.

## Limitations

- One project, one owner, no comparison group.
- Models weren't assigned at random. No head-to-head result exists.
- Prompt categories were coded by one rater, once, who is also an interested party.
- Roles come from task titles by keyword.
- Git history shows authorship of lines, not quality.
- Work done by outside workers through Drive isn't in the token counts.
- Judge agents' findings weren't extracted, so their usefulness is **unknown**.
- Today's evaluator has now read some hidden test output. A fix made by this same session shouldn't count as independently verified.

## To make it a real experiment

Take 10 frozen tasks from this history. Give each to each model three times, same prompt, same repo state, hidden tests connected and verified first, graded blind. Record pass rate, tokens, time and defects. Decide the measures before running.
