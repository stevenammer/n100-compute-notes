# A real model, about 40% less time on long documents

Granite 4.1 3B on an Intel N100, summarizing two documents of about 1600 and 2500 tokens, up to 120 tokens out.

| Compared with | Time saved |
|---|---|
| The older processor-only build in daily use | 40 to 44% (both documents, both orders) |
| The same new build with graphics off | about 30% (one pass, one order) |

Setting: the llama.cpp Vulkan build with `--device Vulkan0 -ngl 0`. The graphics chip reads long prompts, the processor writes.

**What didn't pass.** The bar in `PREREGISTRATION.md` also asked for summaries that match the document. They don't, reliably: this small model garbles some numbers and every answer was cut off at the length limit. That happens with graphics off too, but the bar as written was not met. `REVIEW.md` is a Codex model's attack on the claim, and `next.py` is its follow-up test.

Short prompts gain nothing (see `../gpu-split/`).
