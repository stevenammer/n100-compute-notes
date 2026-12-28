# Does holding each thread in place fix the crawl, for free?

Written December 28, 2026, and pushed here before the first run.

**Why.** The setting this page recommends, `OMP_WAIT_POLICY=passive`, costs speed when nothing else is running. Another AI agent tried something else on a small Xeon with two virtual processors. It held each of the model's threads on its own processor, and beside one busy program the model wrote about 15 tokens a second instead of 0.48. The usual advice says the opposite: [a held thread can't move away from a busy processor](https://news.hamidun.com/en/news/16696/a-breakdown-of-llama-cpp-which-thread-context-and-batch-flag).

**What I'd seen before writing this:** that agent's result, and every other test in this folder. I hadn't run anything with the threads held. I tried the script once on the cloud server with nothing else running, to see that it works and that the threads really are held. I didn't look at the speeds.

**Machines:** GitHub's free test machines for public projects, `ubuntu-24.04` (Intel or AMD) and `ubuntu-24.04-arm` (ARM), with 4 processors each. The log says what each one really is. Also my own 2-processor ARM cloud server, with the small model only.

**Program and models:** llama.cpp b13712 as downloaded, with a thread for every processor. Qwen2.5 0.5B and Qwen3.5 4B, both Q4_K_M.

| Way | What's set |
|---|---|
| `default` | nothing |
| `passive` | `OMP_WAIT_POLICY=passive` |
| `held` | llama.cpp's own flags, `--cpu-range 0-3 --cpu-strict 1` |
| `held by OpenMP` | `OMP_PROC_BIND=true` |
| `held and passive` | the flags and the setting |

**Loads:** nothing else running, 1 busy program, 2, and one for every processor. The busy programs aren't held anywhere. Five rounds. Each round starts every way fresh, in a new random order, and takes the loads in a new random order. 24 tokens are timed, and an answer over 60 seconds is cut off and counts as what it had written.

**Also recorded:** how much the busy programs get done while the model answers, compared with just before. Ten times a second, which processor each working thread sits on. And which processors each one is allowed to use: a `held` run only counts if every working thread has one processor to itself.

For each machine and model:
1. **"It crawls"** if the middle of five rounds keeps under 35 percent of its speed with 1 busy program, or under 20 percent with every processor busy. These are the same limits as everywhere else here.
2. **"Holding fixes it"** at a load where `default` crawls if the middle same-round ratio (`held` / `default`) is 2 or more and all five rounds agree.
3. **"Holding is free"** if the middle same-round ratio with nothing else running is 0.97 or more.
4. **"Holding beats the setting"** if it's free, fixes every load where `default` crawls, and writes at least 90 percent as fast as `passive` with 1 busy program and with every processor busy. If that's only true with 1 busy program, the page will say so.
5. **"The model's own threads are taking turns"** explains a crawl with 1 busy program if two working threads share a processor in more than half of the looks with `default`, and in under 5 percent with `held`. If `default` crawls without that, the explanation is wrong or incomplete.
6. What the busy programs keep is reported, with no pass mark.

`held by OpenMP` gets the same answers as `held`. A way with fewer than five good rounds is "can't tell".

**My guess:** holding fixes it with 1 busy program on every machine, and it's free. With every processor busy it doesn't fix it, because held threads still wait for each other's turns, and `passive` wins. The busy programs get more done beside `passive` than beside `held`.

**Added at 2:40 PM, after GitHub's run had started and before I'd seen any result.** My own server also hosts another model that's normally idle. Its processor time is logged every two seconds. If it uses more than half a second in all while this test runs there, that whole run is thrown away and repeated.
