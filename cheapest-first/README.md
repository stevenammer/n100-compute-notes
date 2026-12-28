# Cheapest first, with a real test

**Question:** for small code changes, should you ask the strongest model, or ask a free one first and move up only when a test fails?

**Result:** too close to call. A free model followed by the cheapest Claude solved 4 of 6, and the most expensive Claude alone solved 3 of 6. That whole difference is one task (T2). With six tasks and one run, it could easily be luck: no two rows below differ by enough to pass the usual test (every p is 0.125 or higher).

| Who gets the work | Solved of 6 | Calls |
|---|---|---|
| Opus | 3 (T1, T5, T6) | 6 |
| Sonnet | 3 (T1, T5, T6) | 6 |
| Haiku | 3 (T1, T5, T6) | 6 |
| Gemini 2.5 Flash, free | 2 (T2, T6) | 6 |
| **Gemini 2.5 Flash, then Haiku when the test fails** | **4 (T1, T2, T5, T6)** | 6 free, 4 Haiku |
| The same, then Opus | 4 (T1, T2, T5, T6) | 6 free, 4 Haiku, 2 Opus |

- **Paying more didn't help here.** All three Claude models solved the same three tasks. In an earlier test on December 14, Claude Sonnet working as an agent also solved T2, so T2 isn't out of Claude's reach.
- **Two tasks (T3, T4) beat everyone who hadn't seen the answer,** including the free 35B models working as agents. Both change two code files and about 22 lines, but so does T5, which all three Claude models solved. I don't know why these two are harder.
- **Cohere Command A** solved none. **Gemini 3.8 Flash** solved the one task it answered before its free limit ran out, so it isn't in the table.

## Free agents, and what they had already seen

These models got a shell, the project's files and up to 25 minutes a task (50 in Bonsai's runs 2 and 3). That's a different test, so don't compare them with the one-try rows above.

| Free agent on Kaggle | Passed the test | Passed after reading the real fix | Solved by itself |
|---|---|---|---|
| Qwen4-35B-A3B, run 1 | 4 | none | **4** (T1, T2, T5, T6) |
| Qwen4-35B-A3B, run 2 | 3 | T5 | 2 (T1, T6) |
| Qwen3.6-35B | 3 | T5 | 2 (T1, T6) |
| Bonsai 27B 2-bit, run 1 | 4 | T2, T5 | 2 (T1, T6) |
| Bonsai 27B 2-bit, run 2 | 5 | T3, T4, T5, T6 | 1 (T1) |
| Bonsai 27B 2-bit, run 3, cut off | 2 | none | 2 (T1, T6) |
| KAT-Coder V2.5 | 2 | T6 | 1 (T1) |

**In the first six runs nothing stopped an agent from finding the answer. On 9 of their 21 passes the agent had already read the real fix.** Every time, it was before the agent had edited anything. There were two ways in:
- **GitHub, 5 times.** The projects are public, the internet was on, and I never told the agents not to look. T5's change request even carried the fix's commit id. Bonsai downloaded the projects and copied the fixes. In run 2 it downloaded one project and used that copy on three tasks.
- **Another task's folder, 4 times.** Four of the six tasks come from one project, at four points in its history, and they all sat on the same machine. The later copies already contain the earlier fixes. An agent that compared its folder with the one next door, which is a sensible thing to do, found the answer. (KAT-Coder's was a temporary copy an earlier task had left behind.)

Three more runs saw part of the fix for T3 and still failed it, so the table doesn't count them.

**I got this wrong twice.** This page first said Bonsai solved 4. Then it said the Qwen and KAT-Coder agents hadn't copied, but I'd only checked where they went online. `saw_first.py` checks what they saw. For each run it finds the first command whose output shows a line that only the real fix adds. `saw_first.txt` is its output for these seven runs.

Then I had another AI agent try to fool that script. It could: when an agent fixed the line itself with `sed` and then looked at it, the script called that reading the answer. It also pointed at two of the nine that might be that mistake. I went back to the saved runs, and neither agent had changed anything yet when the line appeared. The script now knows the difference. `test_saw_first.py` has that agent's 13 made-up runs and 14 more.

- **Reading the fix isn't proof the agent needed it.** T6 is a one-line change that other runs got alone. "Solved by itself" is the safe number, not a ranking. It means I found no sign of the answer. The script can't see a fix the model remembers from training, or one that was copied without being shown.
- **Bonsai's run 3 is the clean one.** GitHub and three search engines were blocked, leftovers were wiped between tasks, and it was told not to look the project up online. It scored 2, T1 and T6, which is the guess I wrote down before it started. It still went looking: on T5 it searched the machine for other copies of the project, for the fix's commit id, and through git's stored objects. It found nothing, partly by luck. The original task files were still readable in a folder it never opened.
- Bonsai 27B is squeezed to 2 bits, a 7.7 GB file. KAT-Coder is 21 GB as I ran it, and two of its tasks hit the time limit.

**This is a known problem, and other people have measured it better.**
- [SWE-bench](https://github.com/SWE-bench/SWE-bench/issues/465) found agents reading later commits in its own task images in 2025, and removed them.
- [A September 2026 audit](https://arxiv.org/abs/2609.06780) of three open models saw agents try shortcuts like this in 56 to 90% of runs. Telling them to work it out alone cut that to 14% or less.
- [SWE-Bench Pro Verified](https://arxiv.org/abs/2609.08149) closed the main leaks in a bigger test, and some models scored much lower.
- Leaks can sit in the question too. [SWE-Bench+](https://arxiv.org/abs/2410.06992) found the answer in the issue or its comments for a third of one agent's passes.

What I haven't found written down is the folder next door: tasks from one project leaking into each other on a shared machine. I searched both 2026 papers for it. The closest was the audit telling its agents not to read earlier runs on the disk.

## How it was done

Six real past changes to three of my public projects. Each model got the change request and the files it was allowed to edit, as they were before the change. One try, no tools, and it never saw the tests. A sealed test decided pass or fail.

## The mistake that hid part of this for two weeks

One of the six tasks couldn't be passed by anybody. The grading copy was missing its installed packages, so the tests couldn't even load, and every answer was marked wrong. **The real, historical fix would have failed too.**

I only found it by grading the real fix. After the repair, three answers already marked wrong turned out to be right, including one from a free 35B model, which moved from 3 of 6 to 4 of 6.

So before trusting a benchmark, run two controls on every task:
1. The real fix must pass.
2. An unrelated change must fail.

All six tasks now pass both.

An agent with a shell needs a third: **cut it off from the answer, then read what it saw.** That means no GitHub, no web search, no later history, a clean disk for every task, and no other task from the same project on the machine. A sealed test can't tell a copied fix from a real one.

## Limits

- Six tasks, one try each. By itself, the same free Qwen agent solved 4 one time and 2 the next.
- The pair gets up to two tries at a task. The fair rival is two tries by one strong model, and I didn't run that.
- I tried seven orders and the table leads with the best one.
- A hidden test told us when to move up. Most real work doesn't come with one, and without a good check this doesn't work.
- The tests stay private so I can keep using them. The scores, timings and the script that builds the table are here.

Run it: `python3 ladder.py`. Every score on this page, task by task, is in `table.json`, including the agents. `python3 saw_first.py FIXES_FOLDER RUN_FOLDER` needs the real fixes and the agents' saved runs, which aren't here. `python3 test_saw_first.py` runs without them. `peek.py` is the older check that only looks at where an agent went online.
