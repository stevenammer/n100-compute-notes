# Is there a middle setting?

Written December 28, 2026, before any run. I have seen all four earlier tests here, so I already know the default collapses and `passive` doesn't.

**The question.** By default a waiting thread checks 300,000 times before it goes to sleep. `OMP_WAIT_POLICY=passive` makes that 0. That stops the collapse when another program is busy, but costs about 5 percent when nothing else is running. Is there a number in between that gives both?

**Settings** (4 threads, ordinary priority, same program, model and switches as `../confirm`)
- `default`: nothing set (300,000).
- `10000`, `1000`, `100`: `GOMP_SPINCOUNT` set to that number.
- `passive`: `OMP_WAIT_POLICY=passive` (0).

**Loads:** nothing else running (three answers per round, because that difference is small), then 1 and 2 busy programs. Five full rounds, new random order each round. Everything is compared inside a round, so rounds may come from different sittings. An unfinished round doesn't count.

**A middle setting wins** only if all of these hold:
1. With 1 busy program, and with 2, it writes at least 90 percent as fast as `passive` on average.
2. With nothing else running, it beats `passive` in at least 4 of the 5 rounds.
3. With nothing else running, it wins back at least half of what `passive` loses against `default`, on average.

If `passive` loses less than 2 percent alone, there's nothing to win back, and the answer is "no need on this laptop". If more than one setting wins, the one that writes fastest alone is the pick; within 1 percent, the smaller number.

**My guess:** 1000 wins. 10000 is slower than `passive` with a busy program. 100 is about the same as `passive`.
