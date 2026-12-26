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
| old setup, first | 39/40 | 715 |
| new setup | 39/40 | 451 |
| new setup | 39/40 | 458 |
| old setup, last | 39/40 | 531 |

No slowdown seen. The first run overlapped other work on the laptop, so compare against 531: about 14% faster. Two runs per setup, one model. The setups differ in program version as well as the graphics split, so this does not say which caused it. An earlier run on short chores (`gpu-split/`) saved no time, with another job using the processor. Raw lines: `short-task-check.txt`.

## Model file format: Q4_0 against Q4_K_M (added later)

Same program and graphics split, both orders.

| | Q4_K_M | Q4_0 |
|---|---|---|
| Long document 1, total seconds | 86.3, 86.9 | 78.1, 78.9 |
| Long document 2, total seconds | 135.8, 137.3 | 121.1, 121.7 |
| 40 short chores, passed | 39 | 38 |
| 40 short chores, total seconds | 434 | 483 |

Q4_0 read long documents faster (about 9 to 12% less total time) but was slower and one task worse on short chores. The chores ran once each. Not switched. The verbose load log did not show which repacked CPU routines were used, so that question stays open.
