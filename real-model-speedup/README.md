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
