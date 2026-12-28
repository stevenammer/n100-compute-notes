# Is it the waiting time?

Written December 28, 2026, before the first run.

**The idea to test:** what hurts is how long a waiting thread keeps a core before it sleeps. GNU OpenMP counts 300,000 checks, not time. On Intel and AMD chips each check includes a pause. On ARM it doesn't. On the ARM server 300,000 checks last 0.20 milliseconds (`how-long/arm.txt`). That would explain why one busy program costs the ARM server about half its speed, and Intel machines nearly all of it.

**The test:** on the same ARM server, make the wait longer and see if it starts to crawl like the laptop. Everything else is the same as `arm/RULES.md`: Qwen3.5 2B Q4_K_M, 2 threads on 2 processors, `llama-bench -p 64 -n 24 -r 1`, normal priority.

| Setting | Checks | Lasts about |
|---|---|---|
| `passive` | 0 | 0 |
| `default` | 300,000 | 0.2 ms |
| `x5` | 1,500,000 | 1 ms |
| `x25` | 7,500,000 | 5 ms |
| `x100` | 30,000,000 | 20 ms |

Loads: nothing else running, and 1 busy program. Four rounds, new random order each round. A run over 180 seconds is stopped; if it was already writing, its speed counts as 24 tokens over 180 seconds, which is faster than the truth.

1. **"It's the time"** if, with 1 busy program, the middle writing speed drops at every step down the table, and `x25` writes at under half of `default`'s speed in all four rounds.
2. **"It's not"** if `x25` keeps 80 percent or more of `default`'s speed. Anything between is "partly".
3. Alone, no setting should matter: every middle speed within 10 percent of `default`'s.

**My guesses, written before running:** `default` 2.8 tokens a second, `x5` 1.2, `x25` 0.5, `x100` 0.2, with 1 busy program.
**And for `how_long` on the laptop, not run there yet:** 300,000 checks last between 5 and 15 milliseconds, at least 25 times longer than on ARM.
