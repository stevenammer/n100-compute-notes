# Is it the waiting, or falling asleep after the waiting?

Written December 28, 2026, before any run. I have seen every earlier laptop test except the finished `../spin`, and two rounds or less of `../dose`.

**Why.** I thought a longer wait does more damage. On the ARM server, the first rows of `../dose` say the opposite: with one busy program, waiting 25 and 100 times longer than the default wrote *faster* than the default. Another AI agent also found that a build without OpenMP, whose waiting threads never sleep, didn't crawl on its Xeon. So maybe the worst case is in the middle: wait a long time, then sleep anyway, and pay for both.

**Settings** (4 threads, ordinary priority, same program, model and switches as `../spin`)
- `default`: 300,000 checks, then sleep.
- `active`: `OMP_WAIT_POLICY=active`, 30 billion checks, which in practice means never sleep.
- `passive`: sleep right away.

**Loads:** nothing else running, 1 and 2 busy programs. Three full rounds, new random order each round. An unfinished round doesn't count.

1. **"Falling asleep late is what hurts"** if `active` writes faster than `default` in all 6 pairs with something else running, and at least twice as fast with 1 busy program on average.
2. **"It's the waiting itself"** if, with 1 busy program, `active` writes less than 1.2 times as fast as `default` on average.
3. Anything else is "partly".

Also reported: how `active` compares with `passive`, and how much work the busy programs keep.

**My guess:** 1. `active` writes about 1.5 tokens a second with 1 busy program, against 0.27 for `default` and 3.4 for `passive`.
