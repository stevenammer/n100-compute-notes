# Which local model should take which chore on an N100?

40 small tasks, 8 per chore, graded by code. llama.cpp b13712, CPU, 4 threads, temperature 0. Plan and task hashes were written before the first run (`PLAN.md`, `preregistered.sha256`).

| Model (file) | Passed | Sort | Pull facts | Reword | Code | Edit | Median s per task | Peak GB |
|---|---|---|---|---|---|---|---|---|
| Granite 4.1 3B Q4_K_M | **38/40** | 7 | 8 | 7 | 8 | 8 | 7.3 | 4.1 |
| LFM2.5 2.6B QAD Q4_0, extra room* | 37/40 | 8 | 8 | 7 | 6 | 8 | 86.9 | 3.4 |
| LFM2.5 8B-A1B Q4_K_M, extra room* | 36/40 | 7 | 6 | 8 | 7 | 8 | 18.8 | 8.8 |
| Gemma 4 E2B Q4_0 | 34/40 | 7 | 8 | 8 | 3 | 8 | 5.5 | 4.4 |
| LFM3 1.7B Q4_K_M | 33/40 | 4 | 8 | 8 | 5 | 8 | 4.3 | 2.0 |
| LFM3 1.7B QAD Q4_0 | 32/40 | 4 | 7 | 8 | 5 | 8 | 4.2 | 2.1 |
| Qwen3.5 2B Q4_K_M | 31/40 | 6 | 8 | 4 | 5 | 8 | 5.7 | 3.4 |
| Qwen3.5 0.8B Q4_K_M | 21/40 | 3 | 7 | 0 | 3 | 8 | 2.5 | 2.4 |

## What I'd use
- If you can keep only one model loaded, use Granite.
- If you can swap models: Granite for code, Gemma E2B for sorting, LFM3 Q4_K_M for pulling facts and rewording.
- Drafting (DFlash2, DSpark) on LFM3: slower than no drafting in both run orders. Skip it.

## Read before trusting
- \* **Added after seeing results.** In the planned run both LFM2.5 models scored 1/40 and 10/40 because they kept thinking despite `--reasoning off` and hit the token cap. The rerun (`run_room.py`) gives 2000 extra tokens and a larger context, which the other models didn't get. The planned-run zeros stay in `results.jsonl`.
- **The rerun's times aren't comparable.** Other builds and tests were using the CPU.
- Gemma's code score is partly the 260-token cap cutting answers off.
- 8 tasks per chore. A one-task gap is noise. One run each.
