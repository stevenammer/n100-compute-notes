# The way most people run it

Written December 28, 2026, before any run. I have seen the other three tests, and two one-round pilots of `four-equal` (`../pilot-first.jsonl`, `../pilot.jsonl`, where it was called `equal`): 3.2 to 3.5 tokens a second alone and about 0.2 with 2 busy programs. So I expect a big gap.

**The question.** My laptop ran the model at low priority, which most people don't do. At ordinary priority, with the 4 threads llama.cpp picks by itself on this chip, does `OMP_WAIT_POLICY=passive` still matter?

**Settings** (same program, model, prompts and switches as `../confirm`)
- `four-equal`: 4 threads, ordinary priority, default waiting. This is the program as downloaded.
- `four-passive`: the same, plus `OMP_WAIT_POLICY=passive`.

**Loads:** 0, 1, 2 and 4 busy programs. Three rounds, new random order each round. It stops if someone uses the laptop, and an unfinished try doesn't count.

**"It matters"** only if both hold:
1. `four-passive` writes faster in all 9 busy pairs.
2. It writes at least 2 times faster on average with 1 busy program.

**Reported either way:** what it costs when nothing else is running, what the other programs keep, and the time for a typical answer (read 300 tokens, write 100).

**My guess:** 5 times or more with 1 busy program, and 0 to 10 percent slower alone.
