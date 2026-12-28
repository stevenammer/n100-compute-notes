# Can small models pull the right number from a messy report?

24 made-up reports with corrected figures, look-alike numbers and different styles. Six numbers each, 144 per model. Run on Kaggle's 4-core processor with llama.cpp and Q4_K_M files, on December 26, 2026.

| Model | All six at once | Seconds per report | One at a time, copy the sentence first | Seconds per report |
|---|---|---|---|---|
| Qwen3.5 4B | 144 of 144 | 47 | 142 of 144 | 188 |
| SmolLM3 3B | 144 of 144 | 32 | 141 of 144 | 33 |
| Granite 4.1 3B | 143 of 144 | 36 | 139 of 144 | 33 |
| Qwen3.5 2B | 143 of 144 | 19 | 125 of 144 | 81 |
| LFM3 1.7B | 142 of 144 | 18 | 99 of 144 | 83 |
| LFM2.5 2.6B | No usable answers | 50 | No usable answers | 189 |

- **Asking for a quote first didn't help.** Every model that answered scored lower that way.
- Most of the drop for the two smallest models was missing answers, not wrong ones. In the LFM3 reply we opened, it copied the whole report instead of one sentence and ran out of room (160 tokens).
- LFM2.5 returned empty text and hit the length limit all 24 times when asked for all six. That's a limit of this setup, not a fair score.
- Times are the middle value per report on Kaggle, not on a laptop.
- One run each. The top models are too close to rank.

Raw: `hard-numbers/` has the 24 made-up reports, the answer key, every reply and the script (`hard.py`, made for Kaggle).
