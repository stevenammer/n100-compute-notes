# Write the code once, then stop asking the model

Can a small model on a cheap laptop solve a repeated chore once, write code for it, and step aside? And how would you know when that code has gone stale?

**Short answer**
- **The laptop's own 4B model couldn't do it.** It wrote usable code for 2 of 12 chores. That's a loss by the rule I set in advance.
- **A free cloud model could, once.** It wrote code for 7 of 12 chores. In the better run, code then answered 44% of everyday messages, and the whole system was as accurate as asking the laptop's model every time (87.3% against 86.5%).
- **Stale code is the real danger.** When the messages changed format and the freshness check was off, accuracy on them fell from 82% to 65% in run 1, 72% in run 2 and 78% in the main run. Checking every tenth answer was still on, and it wasn't enough.

## Results
12 made-up office chores, 80 messages each: 20 to learn from, 40 in the same format, 20 in a changed format. Every rule was fixed and hashed before its run.

| | Laptop model answers everything | Main run: laptop model writes the code | Run 1: free model writes the code | Run 2: free model also answers the 20 examples |
|---|---|---|---|---|
| Chores turned into code | | 2 of 12 | 7 of 12 | 7 of 12 |
| Everyday messages answered by code | 0% | 16% | **44%** | 34% |
| Wrong answers by that code | | 0 of 78 | 3 of 212 | 0 of 163 |
| Everyday messages right overall | 86.5% | 86.5% | 87.3% | **88.8%** |
| Changed messages right overall | 82.1% | 82.1% | 82.1% | 82.1% |
| The same, with no freshness check | | 78.3% | 65.0% | 71.7% |
| Fewer calls to the laptop model | | 10% | 27% | 21% |
| **Passed the bar?** | | **No** | **Yes** | **No** |

The bar: code answers at least 40% of everyday messages, under 2% of its answers are wrong, and overall accuracy is no more than 2 points worse.

Run 2 fails on the first part. An earlier version of this page showed both runs near 50%. That was before the every-tenth check was switched on, which needed the main run to finish.

## What I learned
1. **Don't let a weak model check good code.** Every tenth code answer was compared with the laptop's model, and one disagreement retired the code. On everyday messages that happened 4 times. All 4 times the code was right and the model was wrong. That's what sank run 2.
2. **Checking every tenth answer is too slow to catch stale code.** With no freshness check, 25 to 42 wrong answers got out in runs 1 and 2 before the code was retired.
3. **A plain freshness check helped a lot, but it isn't airtight.** It compares each message with the first 20: new number shapes, or too many new words, and the message goes back to the model. No AI involved. It costs some good messages too. The 82.1% for run 2 flatters it: some of that code was already retired before the changed messages arrived. With nothing retired, 9 changed messages got past it and 6 of those answers were wrong.
4. **Code copies its teacher's mistakes.** The 3 wrong answers in run 1 were the laptop model's own error. When a bill said "pending", it gave a different number.
5. **Judgment didn't turn into code.** Is this a promise, does this time work, is this a complaint, does this alternative fit: all four failed in every run.

## Limits
- The messages and the format changes are made up. Real ones may be harder.
- One run each. One cloud model (Gemini 2.5 Flash) and one laptop model (Qwen3.5 4B).
- 3 wrong of 212 is a small count. The true rate could be anywhere from 0.3% to 4%.
- The laptop was busy and hot for part of this, so I compare calls, not minutes.
- "Fewer calls" counts all 720 later messages. On the 480 everyday ones alone it is 15%, 40% and 31%.
- The rules were written and hashed before the runs, but they were committed here together with the first results, so this history can't prove the order.
- **The idea isn't new.** [PAJAMA](https://arxiv.org/abs/2607.22561) has a model write programs that grade answers, and passes the ones they're unsure about back to a model. [TraceCompiler](https://arxiv.org/abs/2608.02680) and [etchplan](https://pypi.org/project/etchplan/) turn an agent's repeated work into mostly fixed steps. What's here is narrower: on one cheap laptop, how often that code is wrong, and what happens when the messages change. TraceCompiler's authors say they haven't measured that second part.

## Checked by a second AI
On December 27 another AI, working only from a fresh copy of this folder, wrote its own scoring and recomputed every number it could. All of those matched. (It took the meaning of the two checks from my code.) It couldn't redo run 2's choice of which code to keep, because the free model's example answers weren't here. They are now, in `run2/free_model_answers.jsonl`. It also caught two sentences on this page that said more than the data did, and scripts that didn't run from a fresh copy. All three are fixed.

## Next
Use the stronger model as the checker, rewrite the code when messages start coming back, and test all of that on new messages that nobody has tuned against.

## Files
- `DESIGN.md`, `run.py`: the main experiment, fixed before any result. `main/` has its code and answers.
- `REGISTERED.md`, `REGISTERED-2.md` and their hashes: the rules for runs 1 and 2. `run1/` and `run2/` have the code, calls and scores before the every-tenth check.
- `overall.py`, `overall/table.txt`: the whole-system numbers in the table above. From a fresh copy, run `sh layout.sh` first, then `python3 overall.py`. No model is needed, but bubblewrap is, because the written code runs in its sandbox. (The script used to print a believable table of zeros on a computer without it. Now it stops and says so.)
- `make_data.py`, `score.py`, `chores.jsonl`, `truth.jsonl`: the made-up data and the scorer.
