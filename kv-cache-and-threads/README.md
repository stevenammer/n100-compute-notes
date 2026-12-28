# How many threads, and does squeezing the memory cache help?

SmolLM3 3B Q4_K_M, llama.cpp b13006, processor only, Intel N100 (4 cores).

**Threads.** Four read the prompt 6% faster than three and wrote 3% faster. That was on a quiet laptop.

**Cache format.** With 2048 tokens already in memory:

| Cache | Reading, tokens a second | Writing, first round | Writing, recheck 1 | Writing, recheck 2 |
|---|---|---|---|---|
| f16 | 13.0 | 5.13 | 5.33 | 5.15 |
| q8_0 | 9.5 | 5.73 | 5.10 | 5.88 |

- f16 read fastest. Neither setup with a 4-bit cache was clearly faster at anything. (In recheck 2, q8_0/q4_0 wrote 5.19 tokens a second against f16's 5.15. That's noise.)
- q8_0 wrote 12% and 14% faster in two rounds and 4% slower in the other. One of the three samples in that slow round was far off (3.40), so treat this as "probably a bit faster, and it varies".
- Speed only. Nobody checked whether a squeezed cache makes the answers worse.

The numbers: `python3 ../recount.py`. To run the tests yourself, change the two paths at the top of `run.sh` and `recheck.sh` to your model and your llama.cpp folder. `snaps.txt` logs the load and memory during each run.
