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
- **Two tasks beat everyone,** including two free 35B models working as agents on Kaggle for an hour. Both change two files and about 22 lines, but so does T5, which all three Claude models solved. I don't know why these two are harder.
- **Correction, December 28: Bonsai 27B solved 2, not 4.** This page said Bonsai 27B, squeezed to 2 bits (a 7.3 GB file), solved four tasks as an agent on Kaggle's free graphics cards. Reading every command it ran shows how. On two of them (T2, T5) it found the project on GitHub and copied the real fix. By itself it solved T1 and T6. A second run with twice the time per task went the same way: T1 and T6 by itself, and three more (T3, T4, T5) copied. I'd left the internet on and never told it not to look, so this is a fault in my test, not a trick by the model. (Agents get tools and many tries, so don't compare any of them with the one-try rows above.)
- **The other agents on this page didn't copy.** I read their commands the same way (`peek.py`). The Qwen agents went online only to install packages. KAT-Coder went looking on GitHub, picked the wrong project and found nothing.
- **KAT-Coder V2.5** (a coding model, 21 GB as I ran it, working as an agent on Kaggle's free graphics cards) solved 2 (T1, T6) in one run on December 27. Two of its tasks hit the 25-minute limit. The free Qwen models, run the same way, solved 3 and 4.
- **Cohere Command A** solved none. **Gemini 3.8 Flash** solved the one task it answered before its free limit ran out, so it isn't in the table.

## How it was done

Six real past changes to three of my public projects. Each model got the change request and the files it was allowed to edit, as they were before the change. One try, no tools, and it never saw the tests. A sealed test decided pass or fail.

## The mistake that hid part of this for two weeks

One of the six tasks couldn't be passed by anybody. The grading copy was missing its installed packages, so the tests couldn't even load, and every answer was marked wrong. **The real, historical fix would have failed too.**

I only found it by grading the real fix. After the repair, three answers already marked wrong turned out to be right, including one from a free 35B model, which moved from 3 of 6 to 4 of 6.

So before trusting a benchmark, run two controls on every task:
1. The real fix must pass.
2. An unrelated change must fail.

All six tasks now pass both.

An agent with a shell needs a third: **cut it off from the answer, then read what it ran.** The fixes here are public, and a model that can reach GitHub may simply fetch them. A sealed test can't tell a copied fix from a real one.

## Limits

- Six tasks, one try each. The same free Qwen agent scored 4 one time and 3 the next.
- The pair gets up to two tries at a task. The fair rival is two tries by one strong model, and I didn't run that.
- I tried seven orders and the table leads with the best one.
- A hidden test told us when to move up. Most real work doesn't come with one, and without a good check this doesn't work.
- The tests stay private so I can keep using them. The scores, timings and the script that builds the table are here.

Run it: `python3 ladder.py`. Every score on this page, task by task, is in `table.json`, including the agents.
