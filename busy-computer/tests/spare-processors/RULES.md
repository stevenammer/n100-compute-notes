# Is it the spare processors?

Written December 28, 2026, and pushed here before the first run. I've seen every result in the other folders, including the first public test (`../real-tools`).

**What I'm checking.** In the first public test, llama.cpp, Ollama and KoboldCpp all held up beside a busy program with the number of threads they pick themselves. All three crawled with a thread for every processor. That machine runs two threads on each core, so the tools picked 2 threads for 4 processors and left 2 to spare. My laptop's cores run one thread each, so llama.cpp picks 4 for 4 and leaves none.

I think the spare processors are what protected them. If so, taking the spare ones away should make the same tools crawl on the same machine, with the same number of threads.

**How.** The same kind of machine, tools, models and timing as `../real-tools`. Every tool uses its own thread count.
- **Free:** the tool and the busy programs can use all 4 processors.
- **One per core:** `taskset` holds both to one processor on each core, so there's nothing to spare.
- llama.cpp also runs one per core with `OMP_WAIT_POLICY=passive`.

That's 7 ways. Five rounds per model, each in a new random order, and every way starts fresh each time.

For each tool and model:
1. **It only counts** if the tool worked with the same number of threads both times. `busy_check.py` counts the threads that did the work, and I use the middle of its five counts.
2. **"Yes, the spare processors protect it"** if it doesn't crawl when free, and does with one per core. "Crawls" means what it did before: the middle of five rounds is under 35 percent of its own speed with 1 busy program, or under 20 percent with every processor it can use busy.
3. **"No"** if it doesn't crawl with one per core either. My explanation holds only if all six answers are yes, and any no gets reported as a hole in it.
4. **"The setting fixes it"** if llama.cpp crawls with one per core, the middle same-round ratio (with passive / without) is 2 or more at each load where it crawls, and all five rounds agree.

**A loose end from the first test.** Its rule 5 said the setting does something in Ollama with the small model: 0.99, 0.38, 1.42 and 0.81 times the speed at the four loads. Those point both ways, and single rounds ran from 4 to 27 tokens a second, so I think it was luck. The rule was mine, though, so here's a proper check: the small model, a thread for every processor, 20 pairs with and without the setting. **It does something** if at least 16 of the 20 pairs go the same way with 1 busy program, or with 4. Luck alone does that about 1 time in 85 at each load. Otherwise I found no sign of it.

**My guess:** six yeses. The setting fixes llama.cpp with both models. No sign of it in Ollama.
