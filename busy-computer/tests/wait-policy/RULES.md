# Does letting threads sleep at once keep the model useful on a busy laptop?

Written December 28, 2026, 7:16 AM, before any run. The main test (64 cells, `../runs-combined.jsonl`) picked `three-equal`: 3 threads at ordinary priority.

**Why ask.** This llama.cpp build (b13712) waits between steps with OpenMP. `--poll` is only read in builds without OpenMP, so it did nothing in the main test. By default OpenMP threads spin about 300,000 times before they sleep. `OMP_WAIT_POLICY=passive` makes them sleep at once. A core freed that way could finish the work of a thread that is stuck behind another program.

**My guess.** Passive helps when the laptop is busy, and costs a few percent when it's idle. The low-priority version with passive waiting may be the best deal of all, because it could use spare cores without pushing anyone aside.

**Settings**
- `three-equal`: 3 threads, ordinary priority, default waiting. The one to beat.
- `three-passive`: the same, passive.
- `four-passive`: 4 threads, ordinary priority, passive.
- `polite-passive`: 4 threads, Nice 10, weight 30 (today's live setting), passive.

**Loads:** 0, 1, 2 and 4 busy programs. Two rounds, new random order each round. Same model, prompts, timing and "no model" readings as the main test.

**A setting replaces `three-equal` only if all of these hold**
1. It passes the main test's rule, using the main test's `live` numbers: at least 3 times live's writing with 2 busy programs (0.15, so 0.45 or more), at least 90 percent of live's idle writing measured against `three-equal` in this sitting (three-equal was 95 percent of live, so at least 95 percent of three-equal here), and others keep at least 75 percent with 2 busy programs.
2. It writes at least 20 percent faster than `three-equal` with 2 busy programs, on average.
3. It writes faster than `three-equal` in all 6 busy pairs.

If more than one passes, the fastest writer with 2 busy programs wins. If none passes, `three-equal` stays.
