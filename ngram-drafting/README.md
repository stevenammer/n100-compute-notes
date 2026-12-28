# Does guessing ahead from the prompt speed up copying?

N-gram drafting guesses the next words by finding the same run of words earlier in the text. It should shine when the answer repeats the prompt. So four jobs asked for a JSON list back with one word changed in each row, and four asked for free writing.

SmolLM3 3B Q4_K_M, llama.cpp b13006, processor only, Intel N100.

| | Four copying jobs | Four free-writing jobs |
|---|---|---|
| No drafting | 228 s | 91 s |
| `ngram-simple` | 394 s | 102 s |
| `ngram-mod` | 393 s | 102 s |

**It was slower, by a lot.** Only a fifth to a quarter of the guesses were right, and checking a wrong guess costs time on a small processor. The answers came out the same.

**Read this first.** One order only. The reversed round never finished, so the laptop warming up could be part of it. The free-writing jobs had nothing to guess and still took 11 to 12% longer, which hints at how big that part is. The copying gap is 72%.

The numbers: `python3 ../recount.py`. Raw: `rows.json`, `run.log`. To run it, change the two paths at the top of `run.py`.
