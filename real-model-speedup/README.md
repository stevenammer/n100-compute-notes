# Long documents took about 40% less time. The quality bar failed.

Granite 4.1 3B on an Intel N100, summarizing two documents of about 1600 and 2500 tokens, up to 120 tokens out.

| Compared with | Time saved |
|---|---|
| The older processor-only build in daily use | 40 to 44% (both documents, both orders) |
| The same new build with graphics off | about 30% against one later pass, forward order only, different thermal state |

Setting: the llama.cpp Vulkan build with `--device Vulkan0 -ngl 0`. Savings were concentrated in prompt processing. Which device ran which operation hasn't been traced. Times are warm-server requests; startup and model load are excluded.

**What didn't pass.** The bar in `PREREGISTRATION.md` also asked for summaries that match the document. They don't, reliably: this small model garbles some numbers and every answer was cut off at the length limit. That happens with graphics off too, but the bar as written was not met. `REVIEW.md` is a Codex model's attack on the claim, and `next.py` is its follow-up test.

Short prompts gain nothing (see `../gpu-split/`).

An independent read-only audit (Instinct) found no arithmetic counterexample and pushed back on the wording above, which is why it changed.

## Short-task check (added later)

Does the newer build with the graphics split slow down short chores? Same model (Granite 4.1 3B Q4_K_M), 40 chores, both setups, two orders.

| Run | Passed | Total seconds |
|---|---|---|
| old setup, first | 39/40 | 714 |
| new setup, first | 39/40 | 451 |
| new setup, second | 39/40 | 458 |
| old setup, last | 39/40 | 531 |

No slowdown seen. The first run overlapped other work on the laptop, so compare against 531: about 14% faster. Two runs per setup, one model. The setups differ in program version as well as the graphics split, so this does not say which caused it. An earlier run on short chores (`gpu-split/`) saved no time, with another job using the processor. Raw lines: `short-task-check.txt`, and every chore in `short-chores/rows.jsonl`.

## Model file format: Q4_0 against Q4_K_M (added later)

Same program and graphics split, both orders.

| | Q4_K_M | Q4_0 |
|---|---|---|
| Long document 1, total seconds | 86.3, 86.9 | 78.1, 78.9 |
| Long document 2, total seconds | 135.8, 137.3 | 121.1, 121.7 |
| 40 short chores, passed | 39 | 38 |
| 40 short chores, total seconds | 434 | 483 |

Q4_0 read long documents faster (about 9 to 12% less total time) but was slower and one task worse on short chores. The chores ran once each. Not switched. The verbose load log did not show which repacked CPU routines were used, so that question stays open. Raw: `short-chores/`.

## Four more models, both ways (December 27, 2026)

Same laptop (Intel N100, 16 GB, 4 threads). Usual build: llama.cpp b9940, processor only. Graphics build: b13712 with Vulkan, where the graphics chip reads the prompt and the processor writes (`-dev Vulkan0 -ngl 0`). Order: usual, graphics, usual, graphics. The chip was hot the whole time (92 to 96 C), which is how it runs in real use here, so a cool laptop will beat both columns.

| Model | Reading ~800 tokens, usual engine | Graphics engine | Faster | Writing, tokens a second, usual | Graphics | It wins until the answer is this many times the length of the text |
|---|---|---|---|---|---|---|
| LFM2.5-2.6B | 47.4 s | 16.7 s | 2.8 times | 7.0 | 6.1 | 1.9 |
| SmolLM3-3B | 61.3 s | 22.1 s | 2.8 times | 6.1 | 4.9 | 1.3 |
| VibeThinker-3B | 65.7 s | 25.0 s | 2.6 times | 5.8 | 4.8 | 1.2 |
| Qwen3.5-9B | 174.9 s | 58.2 s | 3.0 times | 2.9 | 2.0 | 0.9 |

- **Reading was 2.6 to 3 times faster. Writing was 13 to 31% slower.** An earlier cool-laptop test showed writing unchanged, so don't assume that.
- **This is speed only.** Each text hid a door code and asked for it. Answers were capped at 40 tokens, and 15 of the 32 ended without the code: 14 were still thinking when the cap hit, and one said the code wasn't there. That's all 8 from VibeThinker, 6 from LFM2.5 and 1 from SmolLM3. It was 8 with the usual engine and 7 with the graphics one.
- **It wins unless the answer is about as long as the text you put in.** The last column is where they tie.
- I played back 26 real past requests from these models' logs at the measured speeds. All 26 would finish sooner: 378 minutes becomes 221. That's a calculation, not a re-run. The lengths are in `playback-requests.jsonl`; the requests themselves are private.
- The two setups differ in program version as well as the graphics chip, so this doesn't say which part did the work.
- Two rounds per setup. One writing speed for VibeThinker was far off (1.4 tokens a second, against 4.1 to 5.6). It's in the data.

Two traps if you try it: the newer build has no `--no-mmap` and exits at once if you pass it (use `--load-mode none`). And it keeps old prompts in memory until the machine is full unless you cap it (`--cache-ram 256 --ctx-checkpoints 3`).

Data: `four-models.jsonl`. Script: `four_models.py`.
