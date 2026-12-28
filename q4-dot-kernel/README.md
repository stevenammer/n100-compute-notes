# A small math step, six ways

This is the multiply-and-add step at the heart of running a 4-bit model on a processor, tested by itself. **No AI model got faster from it.** llama.cpp already uses related tricks.

On an Intel N100 (which has AVX-VNNI), `vnni_precomputed` was 1.23 to 1.26 times faster than the next best on a large matrix and 1.33 to 1.34 times on a small one. That's three runs at each size, tied to one core. On a cloud Xeon that didn't hold. In the saved run (`output_dots_cloud/`, five tries, not tied to a core) `avx_vnni` came out ahead, by 1.05 times on the small matrix and 1.01 on the large one. Those gaps are small enough to be noise, so check your own machine.

| To do this | Run this |
|---|---|
| Build it, check every version against slow, plain code, and time it | `sh run.sh` |
| Make a pinned timing file like `output/pin_small_1.csv` | `taskset -c 3 output/q4dot 2048 512 15 > pin_small.csv` |
| The same for the large matrix | `taskset -c 3 output/q4dot 8192 4096 7 > pin_large.csv` |
| Get the numbers above from the saved files | `python3 ../recount.py` |

I didn't note which core the saved files used. The two `taskset` lines make files of the same shape.

- `proof/`: is it exactly right? A model of the code is proven. The compiled program is tested against it, not proven.
- `faster/`: a quicker version by a Codex model.
- `output_first/` and `output_dots_cloud/`: the first try, and a cloud agent's earlier run on a different processor.
