# Fourth machine: a 2-processor ARM cloud server

Written December 28, 2026, before the first run and before any result from `../spin`, `../kaggle` or `../kaggle-middle`.

Machine: a free-tier cloud server, 2 ARM Neoverse-N1 processors, 12 GB. It also hosts another model that's normally idle; if that one does any work during a run, the run is thrown out and repeated. Program: the llama.cpp build that was already on it, which uses GNU OpenMP. Model: Qwen3.5 2B Q4_K_M. Each run is `llama-bench -t 2 -p 64 -n 24 -r 1` at normal priority.

**Settings:** `default` (300,000 checks before sleeping), `1000` (`GOMP_SPINCOUNT=1000`), `passive` (`OMP_WAIT_POLICY=passive`, 0).
**Loads:** nothing else running (three runs per round) and 1 busy program. Five rounds, new random order each round. A run over 180 seconds is stopped; if it was already writing, its speed counts as 24 tokens over 180 seconds, faster than the truth.

1. **"It matters"** if, with 1 busy program, the middle of the five same-round ratios `passive` / `default` for writing is 1.2 or more, and all five rounds agree.
2. **`1000` wins** if with 1 busy program it writes at least 90 percent as fast as `passive` on average, alone it beats `passive` in at least 4 of 5 rounds, and alone it wins back at least half of what `passive` loses. If `passive` loses less than 2 percent alone, there's nothing to win back.

**My guess:** 5 times or more. `1000` wins.
