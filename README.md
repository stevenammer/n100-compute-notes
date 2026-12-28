# What actually speeds things up on an Intel N100

Small, honest experiments on a 4-core, 16 GB laptop. Mostly CPU. Negative results stay in.

**Check it yourself:** `python3 recount.py` works the results out again from the raw files here, and fails if a page says something else. It covers this table, apart from one row about my own private logs, and most of the tables in the folders. It doesn't cover every sentence there. It checks words too. Where the files can settle a verdict, like "slower" or "too close to call", it settles it again. Where they can't, it says so and lists the claim.

I tested the checker by breaking the pages:
- **Numbers:** I changed every number in this table's Result and Limit columns, one step up and one step down. It caught 146 of 148. The other two are numbers that round either way (13.005 and 3.375).
- **Words:** another AI agent wrote false statements for it to catch, in two rounds. The first version only read numbers and caught 3 of 16. After a fix it caught 16 of 20 new ones. Then the agent read the script and found three ways around it.
- **What I did about that:** every page is now fingerprinted too, so any edit at all fails until someone reads the page again and locks it. That shows a page changed, not that it's wrong.

| Question | Result | Limit |
|---|---|---|
| Does a busy computer slow a local model down? (`busy-computer/`) | Badly, if the model has a thread on every processor. One busy program cut llama.cpp from 4.17 to 0.27 tokens a second on the laptop. On GitHub's machine Ollama and KoboldCpp crawled too, and one thread fewer fixed all three: Ollama went from 2.49 to 13.01. With llama.cpp's Linux download, `OMP_WAIT_POLICY=passive` works as well (0.27 to 3.38 on the laptop) | The busy programs are small loops, not real apps. With nothing else running, that setting cost nothing on the laptop but up to 36% elsewhere. On one machine it hardly helped once every processor was busy. Every machine had 4 processors or fewer |
| Do a newer build and letting the graphics chip read speed up a real model? (`real-model-speedup/`) | Speed bar passed, quality bar failed. Long documents: 40 to 44% less time than the older daily build; about 30% against one later same-build pass with graphics off | Two documents. Small model's summaries are unreliable either way |
| Are the fast kernels exactly right? (`q4-dot-kernel/proof/`) | Proven in Lean for a model of the code, then tested against the compiled C. Out-of-range sizes are not guarded | The model-to-compiled-code link is tested, not proven. `expand4` is tested only |
| Can that kernel go further? (`q4-dot-kernel/faster/`) | One core: 2.3 to 2.7x on small, 1.7 to 1.8x on large for six of the seven versions (the seventh gained nothing there: 1.01x). Exact-answer tests pass | Synthetic kernel, not a model |
| Can a model write code once and stop being needed? (`write-once/`) | Not the laptop's own 4B model (2 of 12 chores). With a free cloud model writing the code once: 44% of everyday messages answered by code, 87.3% right against 86.5%. A second run missed the bar at 34% | Made-up messages, one run each. When the message format changed, a freshness check sent those messages back to the model and accuracy held at 82%. With that check off it fell to between 65 and 78%, even though every tenth answer was still checked |
| Does that hold for other models? (`real-model-speedup/`, last section) | Yes for four more models: reading 2.6 to 3 times faster, writing 13 to 31% slower | Speed only: answers were cut at 40 tokens, and 15 of 32 ended without the fact asked for. Two rounds each on a hot laptop; two program versions |
| Can the built-in graphics help? (`gpu-split/`) | With the Vulkan build, prompt reading was 37 to 67% faster, depending on which runs you pair, and writing was no slower. Which chip ran which step isn't traced | One model, speed only |
| Faster 4-bit x 8-bit dot kernel? (`q4-dot-kernel/`) | On an N100, one method was 1.23 to 1.34 times faster than the next best in a small math test, three pinned runs at each of two sizes. On a cloud Xeon it didn't hold: another method came out ahead, by 1.05 on small and 1.01 on large. It needs AVX-VNNI (on Linux, `grep avx_vnni /proc/cpuinfo`) | It did not make any AI model faster |
| How many threads? (`kv-cache-and-threads/`) | 4 beat 3 by only 6% on prompt reading and 3% on writing (SmolLM3 3B) | One model, one build |
| 4-bit KV cache? (same folder) | Not faster. At 2048 tokens deep, f16 read the prompt fastest; q8_0 wrote 12 to 14% faster than f16 in two rounds and 4% slower in one | Speed only, answer quality not scored |
| N-gram speculative drafting? (`ngram-drafting/`) | Slower on copy-heavy jobs: about 393 s against 228 s for four jobs | One order only; the reversed round never finished. Jobs with nothing to draft were 11 to 12% slower too, so a little of the gap may be the laptop |
| Cache validation results by content hash? (`validation-cache/`) | Saved about 34% at 40 repeats in 132 (30% if every check starts a new process), nothing at zero repeats, no wrong answers. Keying by filename got all 12 of the files I changed wrong | Made-up workload. The real repeat rate is unmeasured |
| Which local model for which chore? (`local-model-chores/`) | Granite 4.1 3B passed 38 of 40, more than any other. Drafting models made LFM3 slower | 8 tasks per chore, one run each |
| Can small models pull the right number from a messy report? (`local-model-chores/HARD_NUMBERS.md`) | Qwen3.5 4B and SmolLM3 3B got 144 of 144. Asking for a quote first made every model that answered worse | 24 made-up reports, one run, Kaggle processor |
| What does polling cost an AI agent? (`wake-on-change/`) | 938 checks in a month re-read about 224 million cached tokens; 92% used two tool calls or fewer. A small script now waits instead | One person's private logs. They aren't in this repo, so you can't check this row. Savings after the switch aren't measured yet |
| Should the cheapest model go first? (`cheapest-first/`) | Too close to call. Free Gemini 2.5 Flash, then Haiku when a test failed, solved 4 of 6 real code changes. Opus alone solved 3 | Six tasks, one try. One task makes the difference, so it could be luck. A hidden test decided when to move up |
| Can you trust an agent's score on public code? (same folder) | Not until you've read what it saw. In six runs, 9 of 21 passes came after the agent had read the real fix: 5 from GitHub, 4 in another task's folder on the same machine | Six tasks, free models. Having seen the fix doesn't prove the agent needed it |
| Can small models click the right button? (`small-gui-models/`) | UI-Venus 7B hit 80 of 83 in one app. On 40 general tasks it tied with Sico 4B: 35 each, after 34 and 35 the first time | One run on the app, two on the general tasks. Free Colab and Kaggle graphics cards |

`q4-dot-kernel/DOTS_...CHECKPOINT_01.md` is the earlier cloud-agent write-up this work re-tested.

To try one, you need [llama.cpp](https://github.com/ggml-org/llama.cpp) (most runs used b13712) and a model file such as Granite 4.1 3B Q4_K_M. Change the file paths at the top of the script, then run it. `gpu-split/` is the easiest place to start.

Code: MIT. Written with AI agents (Claude, and ChatGPT for the first kernel checkpoint).
