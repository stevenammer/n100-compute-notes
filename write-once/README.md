# Write the code once with a free cloud model: two runs (December 27, 2026)

12 made-up office chores, 80 messages each: 20 seen, 40 in the same format, 20 in a changed format. A free model (Gemini 2.5 Flash) wrote a small program for each chore. A program is used only if it agrees on 10 examples it wasn't shown. A freshness check then hands back any message that doesn't look like the first 20.

Rules for each run were written and hashed before it ran (REGISTERED.md at 12:56 AM, REGISTERED-2.md at 1:00 AM). One run each. Nothing changed after scoring.

| | Run 1: the laptop's 4B model answered the examples | Run 2: the free cloud model answered them too |
|---|---|---|
| Chores turned into code | 7 of 12 | 7 of 12 |
| Same format: answered by code | 242 of 480 (50%) | 241 of 480 (50%) |
| Same format: wrong | 3 (1.2%; true rate 0.3% to 3.6%) | **0** (true rate could be up to 1.5%) |
| Changed format: answered by code | 0 of 240 | 9 of 240, **6 of them wrong** |
| The same with no freshness check | 60 answered, 51 wrong | 60 answered, 51 wrong |
| Cost to write | 24 free calls, 66 seconds | 34 free calls, 76 seconds |

The bar was at least 40% by code and under 2% wrong. Both runs met it. The third part, overall accuracy against asking the laptop's model every time, waits for the main run.

## What it shows
1. **Thinking once is cheap.** Half the everyday messages needed no AI afterward. The code takes under a thousandth of a second per message. The laptop's model takes about 8.4 seconds.
2. **Knowing when the code is stale is the hard part.** With no check, it answered 60 changed messages and got 51 wrong, without any warning. A plain comparison with the first 20 messages stopped all of that in run 1 and most of it in run 2. Not all.
3. **Code copies its teacher's mistakes.** All 3 errors in run 1 were the laptop model's own error: when a bill said "pending", it gave a different number. The held-back check can't see that, because it compares the code with the same teacher. A better teacher removed them.
4. **Judgment didn't turn into code.** The 4 chores that need it (is this a promise, does this time work, is this a complaint, does this alternative fit) failed in both runs, even with 74 of 80 examples right.

## Limits
- Made-up messages and made-up format changes. Real ones may be harder.
- One run each, 12 chores, one cloud model. One chore was accepted in run 1 and rejected in run 2, so expect some luck either way.
- The freshness check also hands back about 32 good messages out of 274.
- Checking every tenth answer against a model is part of the full design and isn't in these numbers.
- Others have already published versions of turning repeated AI work into code. I haven't done a full search, so I'm not calling any of this new.

## The laptop's own 4B model writing the code
Still running. 2 of its first 7 chores were accepted, against 7 of the same 7 in run 1.

## Next
1. Finish and score the main run, win or lose.
2. Use the hand-back rate as an alarm: when a chore starts handing back more than usual, its code is out of date and should be rewritten.
3. Try it on real repeat work.

## Files
- `DESIGN.md`, `run.py`: the main experiment, fixed before any result. Still running.
- `REGISTERED.md`, `REGISTERED-2.md`, with hashes: the rules for runs 1 and 2, written before each.
- `follow.py`, `follow2.py`: the two runs. They expect `chores.jsonl` in a `data-maker/` folder.
- `run1/`, `run2/`: the code the model wrote, the calls, and the scores.
- `make_data.py`, `score.py`, `chores.jsonl`, `truth.jsonl`: made-up data and the scorer.
