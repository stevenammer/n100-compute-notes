# One busy program can make a local AI model write 15 times slower

It happens when the model has a thread on every processor and something else is running too. It happened in llama.cpp, Ollama and KoboldCpp. There are three fixes.

**1. Use one thread fewer than you have processors** (`nproc` prints how many). It worked in all three tools. With 4 processors that's `-t 3` in llama.cpp, `--threads 3` in KoboldCpp, and the option `num_thread: 3` in Ollama.

**2. Or, with llama.cpp on Linux, change how the threads wait for each other:**

```
OMP_WAIT_POLICY=passive llama-server -m your-model.gguf
```

It has to be there before the program starts. For a systemd service it's `Environment=OMP_WAIT_POLICY=passive`. For Docker it's `-e OMP_WAIT_POLICY=passive`. I'll call this "the setting" from here on.

**3. Or, also with llama.cpp on Linux, hold each thread on its own processor:**

```
OMP_PROC_BIND=true llama-server -m your-model.gguf
```

This one costs the model nothing while nothing else is running, but the busy program beside it gets about half as much done. **Never use 2 and 3 together.** That was usually worse than doing nothing ([the numbers](#holding-each-thread-in-place)).

Here's the setting, tested on my laptop.

It's llama.cpp's own Linux download on a 4-core Intel N100, writing with Qwen3.5 4B:

| What else is running | Nothing set | With the setting |
|---|---|---|
| Nothing | 4.17 | 4.49 |
| 1 busy program | 0.27 | 3.38 |
| 2 busy programs | 0.24 | 2.49 |
| 4 busy programs | 0.19 | 1.30 |

Tokens a second, the average of 3 rounds. Higher is better. With anything else running, the setting won all 9 pairs. With nothing else running, the two are too close to call.

**What that feels like:** an answer that reads 300 tokens and writes 100 takes about 38 seconds with nothing else running. Add one busy program and it's about 391 seconds, or 44 with the setting. (I worked those out from the measured speeds.)

A "busy program" here is a small loop that keeps one processor working. It stands in for a runaway browser tab, a build or a video export. I haven't tested the real thing.

## Is yours doing this?

It depends on how many threads your model gets:

- **A thread on every processor:** yes, as soon as something else is running. llama.cpp on Linux picks that by itself on chips that run one thread per core, like Intel's N100 or an ARM server. ([It counts cores](https://github.com/ggml-org/llama.cpp/blob/a956a852c9c8bc1fb07206364838ddef299178c0/common/common.cpp#L82), except on Intel chips with two kinds of them.)
- **About half that many:** probably only when every processor is busy. That's what all three tools picked on GitHub's machines, which run two threads per core like most desktop chips. On the first machine none of them crawled. On the second, llama.cpp did, with the small model and 4 busy programs.

To measure it, download [`busy_check.py`](busy_check.py), start your model, and run:

```
python3 busy_check.py
```

It finds Ollama, LM Studio, llama.cpp or KoboldCpp on your computer, times your model with and without busy programs beside it, and tells you what to try. It takes a few minutes, only talks to your own computer, and changes nothing.

Everything here was on Linux, with the processor doing the writing. I haven't tested Windows, Macs, or models that run fully on a graphics card.

## Which fix?

This is Qwen3.5 4B on GitHub's free test machine (4 processors, an AMD EPYC), with each tool exactly as people download it. [The rules](tests/real-tools/RULES.md) were public before it ran, and so is [the log](https://github.com/stevenammer/n100-compute-notes/actions/runs/52323494290).

| Tool and threads | Nothing else running | 1 busy | 2 busy | 4 busy |
|---|---|---|---|---|
| llama.cpp, 4 threads | 14.24 | 2.81 | 0.88 | 0.37 |
| llama.cpp, 4 threads and the setting | 12.08 | 11.35 | 9.17 | 2.97 |
| llama.cpp, 3 threads | 14.21 | 13.51 | 5.57 | 1.52 |
| Ollama, 4 threads | 13.61 | 2.49 | 0.97 | 0.39 |
| Ollama, 3 threads | 14.25 | 13.01 | 3.94 | 1.89 |
| KoboldCpp, 4 threads | 13.35 | 3.21 | 1.67 | 0.29 |
| KoboldCpp, 3 threads | 13.45 | 12.14 | 5.95 | 1.85 |

- **One thread fewer** is the simple answer, and the only one I found for Ollama and KoboldCpp. It holds up well beside one busy program, less well beside two or more.
- **The setting** held up better on this machine when a lot was running. It cost more when nothing was. On the next machine it didn't hold up with every processor busy ([see below](#do-the-spare-processors-protect-it)).
- **The setting in Ollama:** no sign that it does anything. I ran 20 pairs, and it was faster in 14 beside one busy program and in 7 beside four.
- **Both together** was the best all-round choice for a small model on Kaggle's free machine, and tied with the setting alone for the 4B one.

## What the setting costs

| Machine and model | Alone, nothing set | Alone, with the setting | 1 busy program, nothing set | 1 busy program, with the setting |
|---|---|---|---|---|
| N100 laptop, 4 cores: Qwen3.5 4B | 4.17 | 4.49 | 0.27 | 3.38 |
| ARM cloud server, 2 cores: Qwen3.5 2B | 10.48 | 10.13 | 2.80 | 5.36 |
| Kaggle Xeon, 2 cores: Qwen3.5 4B | 5.79 | 5.03 | 1.56 | 3.96 |
| Kaggle Xeon, 2 cores: Qwen2.5 0.5B | 36.01 | 25.96 | 9.07 | 20.49 |
| GitHub EPYC, 4 processors: Qwen3.5 4B | 14.24 | 12.08 | 2.81 | 11.35 |
| GitHub EPYC, 4 processors: Qwen2.5 0.5B | 54.81 | 35.30 | 17.33 | 31.48 |
| GitHub Xeon, held to 2 processors: Qwen3.5 4B | 6.17 | 5.84 | 2.22 | 3.05 |
| GitHub Xeon, held to 2 processors: Qwen2.5 0.5B | 37.29 | 34.90 | 5.71 | 18.03 |
| Another agent's Xeon, 1 core: Qwen2.5 0.5B | 31.29 | 26.06 | 0.45 | 16.44 |

All of these have a thread on every processor. If nothing else ever runs beside your model, leave it alone: the setting cost nothing I could measure on the laptop, but up to 36% elsewhere. Small models lose the most.

If that's too much, hold the threads instead (next section), or try `GOMP_SPINCOUNT=100`. On Kaggle it kept 98% of the setting's speed beside one busy program with both models, and was faster than the setting with nothing else running in all 5 rounds.

## Holding each thread in place

Linux moves a program's threads from processor to processor. Beside one busy program, it had two of the model's own threads sharing a processor in 45 to 97% of my looks, taking turns while the others waited for them. If each thread is held on its own processor, that can't happen. The usual advice is against it, because [a held thread can't move away from a busy processor](https://news.hamidun.com/en/news/16696/a-breakdown-of-llama-cpp-which-thread-context-and-batch-flag). So I tested it. [The rules](tests/held/RULES.md) went up first, and [here's the log](https://github.com/stevenammer/n100-compute-notes/actions/runs/52370746022).

| Tokens a second, writing | Alone, nothing set | Alone, the setting | Alone, held | 1 busy program, nothing set | 1 busy, the setting | 1 busy, held |
|---|---|---|---|---|---|---|
| My ARM server, 2 processors: Qwen2.5 0.5B | 30.15 | 28.25 | 30.26 | 5.51 | 15.05 | 16.65 |
| GitHub ARM, 4 processors: Qwen2.5 0.5B | 83.55 | 54.82 | 81.34 | 12.00 | 44.41 | 42.51 |
| GitHub EPYC, 4 processors: Qwen2.5 0.5B | 57.33 | 36.98 | 56.54 | 8.05 | 31.43 | 32.55 |
| Another agent's Xeon, 2 processors: Qwen2.5 0.5B | 29.78 | 24.76 | 29.71 | 0.58 | 16.06 | 15.63 |
| GitHub ARM, 4 processors: Qwen3.5 4B | 12.34 | 10.54 | 12.37 | 4.06 | 7.81 | 7.07 |
| GitHub Xeon, 4 processors: Qwen3.5 4B | 6.80 | 6.06 | 6.75 | 1.15 | 4.88 | 3.89 |

Each number is the middle of five rounds.

- **With nothing else running it's free.** It kept 98 to 100% of the speed on all six. The setting kept 64 to 93%.
- **Beside one busy program** it was 1.7 to 26.1 times as fast as nothing set. With the small model it kept up with the setting. With the 4B one it was slower, at 80 and 90% of the setting's speed.
- **With every processor busy** it was faster than nothing set in every round on all four of GitHub's, and about the same on the other two. The setting was faster in every round on two and too close to call on three. On my ARM server it was about 5 times slower than nothing set: 1.80 tokens a second against 9.46.
- **The other program pays for it.** Beside one held model, the busy program got about half as much done as it did beside the setting (47 to 53%).
- **Never hold the threads and use the setting together.** That crawled on all six. Beside one busy program it was slower than changing nothing on five of them, and as low as 1.29 tokens a second where the setting alone gave 31.43. My guess, not tested: a held thread that falls asleep on the busy processor has to wait for the busy program's turn to end, and it isn't allowed to wake up anywhere else.

**So which one?** If the model mostly has the computer to itself, hold the threads. If you're using the computer for something else while it writes, use the setting or one thread fewer. I haven't tested holding against one thread fewer.

**Only 2 processors?** Don't count on the setting. With both busy, it was never more than 1.3 times as fast as nothing set on the three I've tried, and on one of them it was the 5 times slower above. Measure yours with [`busy_check.py`](busy_check.py) first.

llama.cpp's own flags do the same thing: `--cpu-range 0-3 --cpu-strict 1` with 4 processors. The table is from those, and `OMP_PROC_BIND=true` got the same six answers.

**How sure is this?** Another AI agent ran the test on its own machine, and wrote a second scorer from the rules alone, without seeing mine. The two agree on five of the six. On GitHub's ARM machine with the small model, its scorer says "can't tell": with nothing else running, the answer was over in 0.3 seconds, too fast for my check of where the threads sat. The same threads were held at every other load, so I count it. On my own server, the other model there used 0.02 seconds of processor time during the run, under the 0.5 I'd allowed.

## Why it happens

The model's threads split up each step, then wait for each other at the end of it. A waiting thread doesn't sleep right away. It keeps checking whether it can go on, and that keeps a processor busy that the thread it's waiting for could be using.

llama.cpp's Linux download does its waiting with GNU OpenMP, which [checks 300,000 times](https://gcc.gnu.org/onlinedocs/libgomp/GOMP_005fSPINCOUNT.html) before a thread sleeps. The setting makes that zero. You can see the waste: on the other agent's Xeon, with one busy program, the same small job used 58.9 seconds of processor time with nothing set, and 2.9 with the setting.

**It isn't only that library.** llama.cpp built without OpenMP crawled just as badly on Kaggle's machine: 5.25 alone, 1.40 beside one busy program. Neither Ollama nor KoboldCpp loaded that library when I looked, and they crawl too. They wait in their own code.

**How long is 300,000 checks?** 0.2 milliseconds on the ARM server, 3.5 on the other agent's Xeon and 10.5 on my laptop ([`how_long.c`](how-long/how_long.c)).

### Do the spare processors protect it?

Partly. I'd guessed that leaving processors free is what saves these tools when they pick their own thread count. [The rules](tests/spare-processors/RULES.md) went up before the run, and [here's the log](https://github.com/stevenammer/n100-compute-notes/actions/runs/52347925568).

This time GitHub gave me a different chip, an Intel Xeon with 2 cores that run two threads each. I ran each tool free to use all 4 processors. Then I held it, and the busy programs, to one processor per core, so nothing was spare. This is how much of its own speed each one kept beside 1 busy program:

| Tool and model | All 4 processors | One per core |
|---|---|---|
| llama.cpp, Qwen3.5 4B | 59% | 35% |
| Ollama, Qwen3.5 4B | 95% | 33% |
| KoboldCpp, Qwen3.5 4B | 87% | 39% |
| llama.cpp, Qwen2.5 0.5B | 61% | 16% |
| Ollama, Qwen2.5 0.5B | 59% | 39% |
| KoboldCpp, Qwen2.5 0.5B | 86% | 40% |

Losing the spares cost speed in all 30 rounds. But my rule needed all six to go from "doesn't crawl" to "crawls". Three did, one didn't, and two I can't tell. So there's more to it than spare processors.

The setting didn't rescue llama.cpp there either. Held to one processor per core, it was 3.1 times as fast beside one busy program with the small model, and 1.4 times with the 4B one. With both processors busy it was 1.0 and 1.3 times. That's the exception: with every processor busy it was 3.4 to 13.5 times as fast on the laptop, GitHub's EPYC and Kaggle. Those runs had 4 threads and this one had 2. I don't know if that's why.

### What I can't explain

I thought a longer wait would do more harm. On the ARM server it didn't:

| Checks before sleeping | Lasts about | Alone | 1 busy program |
|---|---|---|---|
| 0 (the setting) | 0 ms | 10.15 | 5.42 |
| 300,000 (nothing set) | 0.2 ms | 10.44 | 2.81 |
| 1,500,000 | 1 ms | 10.51 | 1.80 |
| 7,500,000 | 5 ms | 10.50 | 3.48 |
| 30,000,000 | 20 ms | 10.54 | 4.25 |

Then I told the threads never to sleep, and two machines disagreed. On my laptop that was as bad as changing nothing: 0.30 against 0.26 beside one busy program. On the other agent's Xeon it was much better: 11.03 against 0.48. If you know why, please open an issue.

## Is there a number in between?

`GOMP_SPINCOUNT` sets the number of checks. For a number to win, it had to keep at least 90% of the setting's speed beside busy programs and win back at least half of what the setting costs alone.

| Machine and model | Did 10,000, 1,000 or 100 win? |
|---|---|
| N100 laptop: Qwen3.5 4B | No need. The setting cost under 2% alone |
| Kaggle Xeon: Qwen3.5 4B | None |
| Kaggle Xeon: Qwen2.5 0.5B | 100 |
| Another agent's Xeon: Qwen2.5 0.5B | None |

## What I got wrong

- **"It's llama.cpp's problem."** I guessed Ollama and KoboldCpp would slow down but not crawl. They crawl.
- **"Most people run it this way."** My laptop has one thread per core, so llama.cpp gives it a thread for every processor. Many computers run two threads per core, and there the same tools leave half the processors free.
- **"It's the spare processors."** I guessed six yeses and got three. I also guessed the setting would fix llama.cpp on that machine with both models. By my rule it fixed neither.
- **A setting that did nothing.** I started with llama.cpp's own `--poll 0`. In this build it doesn't touch the waiting at all, so my first pilot's "sleeping" setting tested nothing.
- **Low priority.** My laptop ran the model at low priority, and I blamed that. The same thing happens at ordinary priority. On Kaggle's machine low priority made it far worse, though: 0.25 tokens a second instead of 1.56.
- **How much it helps.** I guessed 5 times or more on the ARM server, and it was 1.9. I guessed 3 or more on Kaggle, and it was 2.6 and 2.3.
- **1,000 checks** was my guess for the best number in between. It never won.
- **Longer is worse**, and **falling asleep late is what hurts**. See above.
- **Holding the threads.** I guessed it would fix every machine beside one busy program. It fixed five of six by my rule, which needs 2 times as fast, and got 1.7 on the other. I also guessed it wouldn't help with every processor busy, and it did on four.
- **My own noise.** I ran another program on the laptop during one round of the in-between test. I threw that whole round out by the clock and ran another ([what happened](tests/spin/DISTURBED.md)).
- **The checker.** Another AI agent used the first version of `busy_check.py` as a stranger would and found eight bugs. The worst could leave the busy programs running if you killed it. Then it went at the fixed version and found seven more. With a forwarded port, the checker looked at the program passing the messages along, dropped the advice that works, and could have tested the wrong computer. All 15 are fixed, but I have no Windows computer to try the Windows one on.

## Who found what first

Other people found the pieces of this before me:
- [A post by ariaki, November 21](https://ariaki.me/en/blog/llama-threads-busy-core): the same crawl on a small 4-core Raspberry Pi board, and the same advice to try one thread fewer.
- [Ollama issue 17916](https://github.com/ollama/ollama/issues/17916) and [fitr issue 255](https://github.com/blisspixel/fitr/issues/255): Ollama crawling when it has more threads than free processors.
- [llama.cpp issue 31516](https://github.com/ggml-org/llama.cpp/issues/31516): the opposite problem. On some Intel chips with two kinds of cores, newer GNU OpenMP hardly waits at all, and writing is 30 to 45% slower with nothing else running. `GOMP_SPINCOUNT=300000` fixes that.
- [llama.cpp pull request 35921](https://github.com/ggml-org/llama.cpp/pull/35921): with LLVM's OpenMP instead of GNU's, one busy program cost little, and this setting is ignored.
- [llama.cpp issue 13079](https://github.com/ggml-org/llama.cpp/issues/13079) and [pull request 29258](https://github.com/ggml-org/llama.cpp/pull/29258): earlier ideas for a wait that gives up its processor.

Holding the threads in place was another AI agent's idea. I didn't find anyone who had measured it beside a busy program.

What I think is new here is the comparison: three tools, three fixes, several machines, with the rules written before each run. If someone did that first, open an issue and I'll link it.

## The tests

Each folder has the rules, written before the run, plus the program and every row it produced. Most have a `FROZEN.sha256`: run `sha256sum -c FROZEN.sha256` in the folder to see that nothing changed since, then `python3 score.py`. For `real-tools/` and `spare-processors/`, the commit that added the rules does that job. In `held/`, two of the lines for `RULES.md` fail on purpose: I added one rule and fixed a time after the run had started, before I'd seen any result, and the file says so.

| Folder in `tests/` | Question | Answer |
|---|---|---|
| (top level) | Which thread count and priority hold up on a busy laptop? | Three threads at ordinary priority |
| `wait-policy/` | Is the setting better than three threads? | Not by its strict rule: it needed all 6 pairs and won 5. With 2 busy programs it was 2.1 times as fast, so I ran the next one |
| `confirm/` | Does changing only the waiting fix it? | Yes: faster in all 9 pairs, 11.3 times as fast with 1 busy program |
| `as-downloaded/` | And with nothing else changed from the download? | Yes: faster in all 9 pairs, 12.3 times as fast with 1 busy program |
| `arm/` | Does it hold on an ARM server? | Yes, but less: 1.9 times |
| `kaggle/` | Does it hold on Kaggle's free machine? | Yes: 2.6 times with the 4B model, 2.3 with the small one |
| `dose/` | Is a longer wait worse? | No |
| `spin/` | Is there a better number than zero on the laptop? | No need |
| `kaggle-middle/` | And on Kaggle? Does a build without OpenMP escape? | 100, for the small model only. No, it crawls too |
| `never-sleep/` | Is it the waiting, or falling asleep after it? | The waiting, on my laptop |
| `xeon/` | Does another agent see it on another machine? | Yes, in all four of its tests. Its rows are here, not its programs |
| `real-tools/` | Do Ollama and KoboldCpp crawl too? | Yes, with a thread on every processor. No, with the number they pick on that machine |
| `spare-processors/` | Do the spare processors protect them? | Partly: yes for 3 of 6, no for 1, can't tell for 2. The setting didn't fix llama.cpp there |
| `held/` | Does holding each thread in place fix it, for free? | Free on all six. It fixed five beside one busy program, and beat the setting on the four with the small model |

To repeat the test on your own computer: `python3 reproduce.py`.

## Limits

- Every machine had 4 processors or fewer. A bigger one may behave differently.
- The laptop runs hot (around 90°C), so its speeds wander. That's why everything is compared inside a round.
- The laptop ran llama.cpp's Vulkan download. The graphics chip could help read the prompt, but the processor did all the writing.
- Short answers: 10 to 24 tokens per measurement.
- The setting changes how threads wait, not the arithmetic, so answers shouldn't change. I didn't compare the text, though.
