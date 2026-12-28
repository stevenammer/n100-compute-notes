# Does the local model still work when the laptop is busy?
Written December 27, 2026, before the timed runs.

**Why.** At 9:13 this morning the live model took 177 seconds to write 47 tokens while a test suite ran beside it. Alone, it writes about 4 to 6 tokens a second.

**What takes turns.** The same model, engine and question under five settings, in a new random order each round:
- `live`: 4 threads, wait by spinning, low priority (Nice 10, weight 30). What runs today.
- `sleepy`: the same, but threads sleep while they wait (`--poll 0`).
- `three`: 3 threads, sleeping, low priority.
- `equal`: 4 threads, spinning, ordinary priority (Nice 0, weight 100).
- `three-equal`: 3 threads, sleeping, ordinary priority.

**What else is running.** Nothing, then 2 busy programs, then 4 busy programs, at ordinary priority.

**Measured**
1. Writing speed, from the engine's own clock (24 tokens).
2. Reading speed (about 300 new tokens).
3. The cost to everything else: how much work the busy programs still get done, and how late a small 10 ms timer wakes up, which stands in for a sluggish screen.

**A setting wins if** it writes at least 3 times faster than `live` with 2 busy programs, loses no more than 10 percent when the laptop is otherwise idle, and costs the other programs no more than 25 percent of their work. If none does, nothing changes.

**Change at 9:30 AM, after seeing only `equal` (3.45 words a second alone, 0.2 with 2 busy programs):** 24 written tokens took over two minutes per cell, so the pilot and the full test use 10 written tokens and about 150 read ones. The settings, loads and win rule are the same. The rows from the first try are kept in `pilot-first.jsonl` and not counted.

**The full test, written at 9:50 AM after two one-round pilots (`pilot.jsonl`, `pilot2.jsonl`).** The pilots showed four threads fail badly as soon as anything else runs, whatever the priority. So the full test drops `sleepy`, `three` and `equal` and runs four settings: `live`, `three-equal`, `two-equal` (2 threads, sleeping, ordinary priority) and `three-mid` (3 threads, sleeping, Nice 5, weight 60). Loads: 0, 1, 2 and 4 busy programs. Four rounds, new random order each round.
- The cost to other programs is now measured against a "no model" reading taken right before and right after each cell, because the chip's heat moved that baseline by 25 percent between pilots.
- The win rule doesn't change. If more than one setting passes, the one that writes fastest with 2 busy programs wins.
- Also reported, not part of the rule: the total work other programs lose for one whole answer. A slow answer takes a little for a long time.
