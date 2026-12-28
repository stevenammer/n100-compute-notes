# One change, tested on its own

Written December 28, 2026, 7:34 AM, before any run. I have seen both earlier tests (`../runs-combined.jsonl`, `../wait-policy/runs.jsonl`), so this checks a result I already expect.

**The question.** A local model runs at low priority so it stays out of the way (4 threads, Nice 10, CPU weight 30). As soon as one other program is busy, it writes about 17 times slower. Does `OMP_WAIT_POLICY=passive`, and nothing else, fix that?

**Settings** (same program, model, prompts and switches for all, no `--poll`)
- `live`: 4 threads, Nice 10, weight 30. Today's setting.
- `live-passive`: exactly the same, plus `OMP_WAIT_POLICY=passive`.
- `three-equal`: 3 threads, ordinary priority. The winner of the first test.
- `four-passive`: 4 threads, ordinary priority, passive.

**Loads:** 0, 1, 2 and 4 busy programs. Three rounds, new random order each round. The laptop has scheduled jobs, so a block only starts if it can finish before the next one, and waits two minutes after it. The test stops if someone uses the laptop.

**Answer 1, the single change.** Yes only if all of these hold:
- `live-passive` writes faster than `live` in all 9 busy pairs.
- It writes at least 3 times faster on average with 1, with 2 and with 4 busy programs.
- With nothing else running it writes at least 90 percent as fast.

**Answer 2, which setting to recommend.** Time for a typical answer (read 300 tokens, write 100) at each of the four loads, combined with a geometric mean. A setting must keep at least 90 percent of `live`'s idle writing, and other programs must keep at least 75 percent of their work with 2 busy programs. The lowest combined time wins. If others are within 10 percent of it, the one that costs other programs the least work per answer wins (average of the 1, 2 and 4 loads).

An unfinished round doesn't count. If fewer than three full rounds finish, the result is reported as unfinished and picks nothing.
