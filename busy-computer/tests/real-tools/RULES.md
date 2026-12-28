# The tools people really use

Written December 28, 2026, and pushed here before the first run. I've already seen the laptop tests (all but the end of the middle-setting one), the ARM tests and another AI agent's three tests on a Xeon. I haven't seen any result for Ollama, for KoboldCpp, or for the plain llama.cpp download on a machine like this one.

I first set this up on Kaggle. Kaggle stopped it within six minutes, before any result was saved, and gave no reason. The rules below are the same ones; only the machine changed.

**Machine:** GitHub's free test machine for public projects (`ubuntu-24.04`, 4 virtual processors). Each model runs as its own job, so the two may land on different processors. Nothing is compared across jobs. The program is [`reproduce.py`](../../reproduce.py), and the run's log is public.

**Tools, as downloaded for Linux:** llama.cpp b13712, Ollama 0.40.26, KoboldCpp 1.127.1 (the build without CUDA).

**Models, the same files for all three:** Qwen3.5 4B Q4_K_M and Qwen2.5 0.5B Q4_K_M, with a 2,048-token context.

**What each one waits with, from its own build files:** llama.cpp's download uses GNU OpenMP. Ollama's Linux build turns OpenMP off (`GGML_OPENMP: OFF` in `llama/server/CMakePresets.json`), though its Dockerfile still copies the library if it's there. KoboldCpp's Makefile never mentions it. The test records which library each one really loads.

**Ways to run them**
- llama.cpp: its own thread count, the same plus `OMP_WAIT_POLICY=passive`, a thread for every processor, that plus passive, and one thread fewer.
- Ollama: its own thread count, a thread for every processor, that plus passive, and one thread fewer.
- KoboldCpp: its own thread count, a thread for every processor, and one thread fewer.

[`busy_check.py`](../../busy_check.py) times 24 tokens with 0, 1, 2 and 4 busy programs. Five rounds per model. Each round starts every way fresh, in a new random order. An answer over 60 seconds is cut off and counts as what it had written.

For each model:
1. **"It crawls"** if the middle of five rounds keeps under 35 percent of its speed with 1 busy program, or under 20 percent with every processor busy. (`busy_check.py` uses the same limits.)
2. **"The setting fixes it"** if it crawls, the middle same-round ratio (with passive / without) is 2 or more at each load where it crawls, and all five rounds agree.
3. **"One thread fewer fixes it"**: the same test, one thread fewer against a thread for every processor.
4. **What each costs:** the same ratio with nothing else running.
5. **The setting should do nothing in Ollama:** every middle ratio between 0.8 and 1.25. If not, my explanation is wrong or incomplete.

A way with fewer than five good rounds is "can't tell".

**My guess:** with their own thread count (2 on this kind of machine) none of them crawls with 1 busy program. With a thread for every processor llama.cpp crawls and the setting fixes it. Ollama and KoboldCpp slow down but don't crawl. The setting does nothing in Ollama. One thread fewer helps all of them with 1 busy program, and costs up to a quarter with nothing else running.
