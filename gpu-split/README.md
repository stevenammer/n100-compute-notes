# Let the built-in graphics read, let the processor write

llama.cpp b13712 (official Vulkan build), Granite 4.1 3B Q4_K_M, Intel N100, `llama-bench -p 512 -n 128 -r 3`, tokens per second.

| Setup | Flags | Reading the prompt | Writing the answer |
|---|---|---|---|
| Processor only | `-dev none -ngl 0` | 19.7 to 23.4 | 6.45 to 6.52 |
| Graphics only | `-dev Vulkan0 -ngl 99` | 33.7 to 34.4 | 4.35 to 4.49 |
| **Split** | `-dev Vulkan0 -ngl 0` | **32.0 to 32.9** | **6.48 to 6.80** |

The split setup keeps the model on the processor and lets the graphics chip handle large prompt batches. Reading got 37 to 67% faster, depending on which runs you pair, and writing didn't slow down. (`gpu-vs-cpu.log` ends at the start of its fourth round, with no numbers for it.)

Limits: one model, one build, a synthetic speed test, one evening, a warm machine. Answer quality on the graphics path wasn't scored.

## Follow-up: real chores

Same 40 small tasks, processor only against split, one run each, while another job was using one core.

| | Passed | Total time |
|---|---|---|
| Processor only | 38/40 | 594 s |
| Split | 39/40 | 654 s |

Answers were as good (34 of 40 word for word the same; `chores.jsonl` has a fingerprint of each). **No time saved here**: these prompts are short, and the gain is only in reading long ones. The other job makes the timing unreliable either way. Whole-request timing on long documents came later: see `real-model-speedup/`.
