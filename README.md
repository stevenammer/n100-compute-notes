# What actually speeds things up on an Intel N100

Small, honest experiments on a 4-core, 16 GB laptop. Mostly CPU. Negative results stay in.

| Question | Result | Limit |
|---|---|---|
| Is it real on an actual model? (`real-model-speedup/`) | Speed bar passed, quality bar failed. Long documents: about 40% less time than the older daily build; about 30% against one later same-build pass with graphics off | Two documents. Small model's summaries are unreliable either way |
| Are the fast kernels exactly right? (`q4-dot-kernel/proof/`) | Proven in Lean for a model of the code, then tested against the compiled C. Out-of-range sizes are not guarded | The model-to-compiled-code link is tested, not proven. `expand4` is tested only |
| Can that kernel go further? (`q4-dot-kernel/faster/`) | One core: about 2.5x on small, 1.6 to 1.7x on large, exact-answer tests pass | Synthetic kernel, not a model |
| Can the built-in graphics help? (`gpu-split/`) | With the Vulkan build, prompt reading was 40 to 60% faster and writing unchanged. Which chip ran which step isn't traced | One model, speed only |
| Faster 4-bit x 8-bit dot kernel? (`q4-dot-kernel/`) | AVX-VNNI with a precomputed correction beat the next best by about 1.25x (large) and 1.34x (small) in three pinned runs | Synthetic integer kernel, not a model. It doesn't mean any model got faster |
| How many threads? (`kv-cache-and-threads/`) | 4 beat 3 by only 6% on prompt reading and 3% on writing (SmolLM3 3B) | One model, one build |
| 4-bit KV cache? (same folder) | Not faster. At 2048 tokens deep, f16 read the prompt fastest; q8_0 wrote about 11% faster than f16 | Speed only, answer quality not scored |
| N-gram speculative drafting? (`ngram-drafting/`) | Slower on copy-heavy jobs: about 393 s against 228 s for four jobs | One order only. The reversed round never finished |
| Cache validation results by content hash? (`validation-cache/`) | Saved about 34% at 40 repeats in 132, nothing at zero repeats, no wrong answers. Keying by filename gave 12 wrong answers | Made-up workload. The real repeat rate is unmeasured |
| Which local model for which chore? (`local-model-chores/`) | Granite 4.1 3B passed 38 of 40, more than any other. Drafting models made LFM3 slower | 8 tasks per chore, one run each |

`q4-dot-kernel/DOTS_...CHECKPOINT_01.md` is the earlier cloud-agent write-up this work re-tested.

Scripts expect llama.cpp and GGUF models. Edit the paths at the top.

Code: MIT. Written with AI agents (Claude, and ChatGPT for the first kernel checkpoint).
