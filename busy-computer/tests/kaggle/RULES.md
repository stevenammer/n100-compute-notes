# Third machine: does letting the threads sleep help a busy computer?

Written December 28, 2026, before the first run. Machine: a free Kaggle processor-only session (usually 4 virtual processors).
Program: the official llama.cpp b13712 Linux download, unchanged. Models: Qwen3.5 4B Q4_K_M (the laptop's) and Qwen2.5 0.5B Q4_K_M (Instinct's).
Each test reads 64 tokens and writes 24 with `llama-bench -p 64 -n 24 -r 1`. Busy programs are plain Python counting loops at normal priority: 0, 1, 2 or 4 of them.

Settings (N = number of processors):
- A: N threads, as downloaded
- B: N threads, `OMP_WAIT_POLICY=passive`
- C: N-1 threads, as downloaded
- D: N-1 threads, passive
- E: A at `nice -n 10`
- F: B at `nice -n 10`

Three rounds per model, a new random order each round. A test that takes over 300 seconds (4B) or 120 (0.5B) is stopped. If it was still writing, its speed is counted as 24 tokens over the whole time limit, which is faster than the truth, so it can't exaggerate the gap.

## What decides it
1. **"It matters"**: at normal priority with 1 busy program, the median same-round ratio B/A for writing is 1.2 or more, and all three rounds agree. Judged for each model separately.
2. **What it costs**: the same ratio with nothing else running. Reported either way.
3. **Best all-round at normal priority**: of A to D, the highest geometric mean of the four median writing speeds. A lead under 5% is a tie.
4. **What the other programs lose**: their counting speed during the test, over their speed just before and after.
5. **Why**: processor seconds used, and how often threads gave up the processor by choice or by force. If the default uses far more processor time for the same work, that supports "it waits by spinning". It's evidence, not proof.

## My guess
B/A is 3 or more at 1 busy program for both models. It costs 5 to 20% with nothing running. D is the best all-round. E is the worst.
