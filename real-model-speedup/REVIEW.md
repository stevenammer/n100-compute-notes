# Faster requests, failed summary check

**The timing threshold passed. The preregistered win didn't.** On these two inputs, split cut warm-server request time by 39.8% to 44.4% versus daily. The same-build estimate is about 30%, based on one later CPU pass. The split summary of the second input gets the central comparison wrong.

## What the clock supports

Seconds from the client, including the response. Savings are 100 × (1 − split / baseline), calculated from rounded rows in results.jsonl and control.jsonl.

| Order | Input tokens | Daily | Split | Saved vs daily | New CPU | Saved vs new CPU |
|---|---:|---:|---:|---:|---:|---:|
| Forward | 1,615 | 132.9 | 80.0 | 39.8% | 112.9 | 29.1% |
| Forward | 2,499 | 218.1 | 128.4 | 41.1% | 183.3 | 30.0% |
| Reverse | 1,615 | 144.9 | 80.8 | 44.2% | missing | unknown |
| Reverse | 2,499 | 233.6 | 129.8 | 44.4% | missing | unknown |

- The 20% daily threshold clears in all four cells. “40 to 45%” is approximate. The larger numbers depend on the slower reverse daily run.
- Prompt processing explains 50.0 of 52.9 seconds saved and 89.7 of 89.7 forward. Reverse savings on the longer input actually include a 0.9 s generation **penalty**. Against newcpu, prompt savings alone are 28.3 and 50.9 s. Longer answers, short inputs and shared prefixes could shrink or erase the advantage.
- The 1024 variant changes both logical and physical batch settings. Its wall times differ from split by −1.8 to +0.2 s. No persuasive extra gain.
- The parent directory's JSONL files match these byte for byte. I used its control.py, logs and the first 7,000 characters of each source, as in run.py. The longer document ends mid-formula in the prompt.

## Why quality fails

All 14 responses used 120 generated tokens. None delivers four complete bullets. The logs' input truncation flag doesn't establish answer completeness. The outputs repeat within each configuration and split matches the 1024 variant, but the three backend choices give distinct text despite greedy settings.

- **doc2** gives 6.79× for the small four-thread tile4 result against the one-thread baseline (58.93 / 8.68). Split credits row or row_late. Its “26” and “137” are uses needed to repay conversion costs, not reductions in median time. Both errors recur in both orders. Daily gets the quoted 22.10 and 4909.28 µs right but ends at “For”. Newcpu overstates the case against conversion, which can pay off with reuse.
- **doc1** supports about 66 hours and one recorded passing suite out of seven before the reruns. “Only 1 of 7 ... passed” blurs missing evidence with failure. Split suggests features were removed and attributes the conclusion to older-commit reruns, overlooking changed rules, broken harnesses and unresolved runs.

Check future summaries blind against the exact excerpts for units, baselines, omissions and complete bullets. Count retries or longer answers in time to usable output. These rows can't price that cost.

## What could explain or limit the result

- **Order and heat are visible.** Daily ran first and last, split second and fifth, 1024 twice in the middle. Daily doc1 started at 71 then 92 °C and slowed 12.0 s. Split started at 88 then 90 and slowed 0.8 s. Doc2 always came second at 94 to 96 °C. A 45 s pause didn't reset starting conditions. Even the coolest daily loses, so initial heat alone is a poor explanation. One zone sampled before each request can't prove throttling. Clock rates, ambient temperature, background work and sustained power limits are unknown.
- **Build and device are separate comparisons.** Daily's mutable current link now points to b9940. Split uses b13712 with its own libraries. Newcpu uses that same directory with --device none. It's already 15.0% and 16.0% quicker than forward daily. Compiler, kernels, defaults and libraries could all contribute. The post hoc control ran separately after the series, once at 90 and 94 °C. Its forward label doesn't make it interleaved. There's no reverse replication or historical binary hash.
- **Device placement remains an inference.** Zero offloaded layers and a selected device don't identify where each operation ran. The split log reports a Vulkan0 compute buffer size mismatch (70.28 vs 65.77 MiB). That's evidence of allocation, insufficient to prove the exact prompt/decode split or a performance fault. Verify with per-phase device traces before attributing the mechanism.
- **No sign of a large prompt cache hit.** Requests explicitly disabled cache_prompt and evaluated identical full counts per document. A fresh server got a tiny warmup before each pair. OS page cache, shader compilation and first large graph setup could still differ. Server startup, model load, warmup and cooldown are outside wall time. Server timings closely track that wall time. This is one local slot with no queue or concurrent users.
- **Memory and energy are unmeasured.** Shared RAM traffic, resident memory, swapping and display contention could change the outcome. A buffer warning isn't a peak memory measurement. CPU and graphics can compete for power and cooling. No wattage, joules per request or battery data supports an efficiency claim.
- **Little independent replication.** Two fixed excerpts on one machine, model, quantization, context and output cap give one observation per order per cell. Reversing configuration order leaves document position fixed. No credible tail latency, uncertainty interval or general workload estimate follows. Keep failures and confirm any selected winner on fresh documents.

## Follow-up design

next.py crosses forward/reverse configuration order with both document orders. Compare within each block. The six entries include daily, adjacent same-build CPU and split, split with two batch threads to test CPU contention while keeping four generation threads, and matched CPU and split cache trials. There's no matching Granite Q4_0 in ~/models.

For cache trials the first full summary primes the slot, then the identical request repeats immediately. Keep both costs. Compare repeat against repeat, check evaluated tokens and cache counts, and report the two-request total separately. This is an optimistic reuse case. A changed prefix or evicted slot can undo it. Compare uncached tuning against split separately from the original daily test. Require the same 20% threshold across documents and orders plus source fidelity before claiming another win. Missing cells stay unresolved.
