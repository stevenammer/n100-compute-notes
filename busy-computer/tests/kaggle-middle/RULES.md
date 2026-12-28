# The middle setting, and a build without OpenMP, on a 4-processor server

Written December 28, 2026, before the first run and before seeing any result from `../kaggle` or `../spin`. Instinct's tests on a one-core machine showed that a build without OpenMP doesn't collapse there. It hasn't been tried with more cores.

Machine: a free Kaggle processor-only session (usually 4 virtual processors). Program: llama.cpp b13712, built twice from the same source with the same switches, once with OpenMP and once without. Models: Qwen3.5 4B Q4_K_M and Qwen2.5 0.5B Q4_K_M. Each run is `llama-bench -p 64 -n 24 -r 1` with one thread per processor at normal priority. Busy programs are plain Python counting loops.

**Settings**
- With OpenMP: `default`, `10000`, `1000`, `100` (`GOMP_SPINCOUNT` set to that), `passive` (`OMP_WAIT_POLICY=passive`). Before the first run, the library itself is asked to print the number it's using for each.
- Without OpenMP: `own` (llama.cpp's own threads, as built) and `own-0` (the same with `--poll 0`).

**Loads:** nothing else running (three runs per round), then 1 and 2 busy programs. Five rounds per model, new random order each round. A run that takes over 300 seconds (4B) or 120 (0.5B) is stopped. If it was already writing, its speed counts as 24 tokens over the whole limit, which is faster than the truth.

**Question 1: is there a middle setting?** Judged for each model with the same three rules as `../spin`: at least 90 percent of `passive`'s writing speed with 1 and with 2 busy programs; faster than `passive` alone in at least 4 of 5 rounds; and at least half of `passive`'s loss won back alone. If `passive` loses less than 2 percent alone, there's nothing to win back.

**Question 2: does the build without OpenMP collapse?** For each model, with 1 busy program:
- "No collapse" if `own` keeps at least 40 percent of its speed alone in all five rounds. (One busy program on 4 processors should cost at most about a quarter to a half.)
- "`--poll 0` matters" if the middle of the five same-round ratios `own-0` / `own` is 1.2 or more and at least 4 of 5 rounds agree.

**My guess:** 1000 wins for both models. `own` doesn't collapse, but `passive` or 1000 still beats it when something else is busy.
