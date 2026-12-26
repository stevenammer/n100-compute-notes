# Q4 × int8 on the Intel N100

**Keep the original Q4 layout by default.** For 2048 × 512, use `tile4`. For 8192 × 4096, use `row` on one thread or `row_late` on four. The latter two are close enough that I'd keep just `row` if simplicity matters. These choices are for the measured shapes. There's no automatic crossover heuristic in `best.c`.

| Original layout | 1 thread vs baseline | 4 threads vs baseline | 4 threads vs 1-thread baseline |
|---|---:|---:|---:|
| Small | 58.93 → 23.61 µs (2.50×) | 22.22 → 8.68 µs (2.56×) | 6.79× |
| Large | 2313.11 → 1314.07 µs (1.76×) | 942.68 → 855.43 µs (1.10×) | 2.70× |

With reused weights, the best single-thread medians were 22.10 µs with expanded weights on small and 1292.64 µs with interleaved Q4 on large. Setup costs matter. Neither layout won on four threads.

## Measurements

Times are **median µs per call (25th, 75th percentile)** across 21 randomized trials. Quartiles are the 6th and 16th sorted observations. Speedups use the baseline median at the same thread count. Scaling divides the one-thread median by the four-thread median. The setup and read-only controls are separate timings. [Raw trials](trials.csv) include order, wall time, loop count and checksum. No samples were removed.

### 2048 × 512, 512 KiB of Q4

| Kernel or control | 1 thread | Speedup | 4 threads | Speedup | Scaling |
|---|---:|---:|---:|---:|---:|
| vnni_precomputed | 58.93 (58.72, 59.39) | 1.00× | 22.22 (20.89, 22.81) | 1.00× | 2.65× |
| row | 25.16 (25.01, 25.39) | 2.34× | 11.32 (10.15, 12.33) | 1.96× | 2.22× |
| row_late | 24.64 (24.54, 24.68) | 2.39× | 10.78 (10.03, 11.77) | 2.06× | 2.28× |
| tile4 | 23.61 (23.46, 23.83) | 2.50× | 8.68 (8.60, 9.08) | 2.56× | 2.72× |
| late4 | 23.86 (23.67, 24.12) | 2.47× | 9.17 (8.48, 10.00) | 2.42× | 2.60× |
| prefetch4 | 24.02 (23.90, 24.14) | 2.45× | 9.15 (8.66, 10.94) | 2.43× | 2.63× |
| pack4 | 23.89 (23.76, 23.95) | 2.47× | 9.02 (8.60, 10.84) | 2.46× | 2.65× |
| expand4 | 22.10 (21.93, 22.25) | 2.67× | 9.96 (9.27, 10.78) | 2.23× | 2.22× |
| pack4_setup | 20.29 (20.15, 21.09) |  | 19.46 (18.61, 20.86) |  | 1.04× |
| expand4_setup | 38.38 (37.75, 40.24) |  | 37.15 (36.53, 42.20) |  | 1.03× |
| read_only | 7.12 (7.03, 7.44) |  | 4.61 (4.43, 5.12) |  | 1.54× |

### 8192 × 4096, 16 MiB of Q4

| Kernel or control | 1 thread | Speedup | 4 threads | Speedup | Scaling |
|---|---:|---:|---:|---:|---:|
| vnni_precomputed | 2313.11 (2301.54, 2318.91) | 1.00× | 942.68 (890.29, 984.78) | 1.00× | 2.45× |
| row | 1314.07 (1311.06, 1325.46) | 1.76× | 891.22 (859.44, 914.99) | 1.06× | 1.47× |
| row_late | 1316.17 (1310.57, 1323.49) | 1.76× | 855.43 (781.49, 884.29) | 1.10× | 1.54× |
| tile4 | 1374.41 (1369.91, 1379.57) | 1.68× | 869.35 (792.79, 885.17) | 1.08× | 1.58× |
| late4 | 1376.60 (1373.95, 1388.60) | 1.68× | 875.90 (810.71, 891.24) | 1.08× | 1.57× |
| prefetch4 | 1387.32 (1380.75, 1396.73) | 1.67× | 889.17 (862.64, 909.67) | 1.06× | 1.56× |
| pack4 | 1292.64 (1288.49, 1301.50) | 1.79× | 868.92 (784.01, 886.99) | 1.08× | 1.49× |
| expand4 | 2285.13 (2274.68, 2305.36) | 1.01× | 1659.97 (1643.95, 1721.32) | 0.57× | 1.38× |
| pack4_setup | 2916.66 (2882.39, 2949.97) |  | 2609.84 (2573.58, 2909.55) |  | 1.12× |
| expand4_setup | 4909.28 (4862.29, 4947.18) |  | 4587.90 (4485.11, 4666.04) |  | 1.07× |
| read_only | 1164.82 (1152.28, 1169.31) |  | 875.99 (793.43, 886.39) |  | 1.33× |

## What helped and what failed

- **Compute cost on small matrices.** The original calls a function, reduces eight lanes and subtracts a correction every 64 weights. `row` keeps two independent vector sums across the row, reduces once and subtracts one shared correction. That alone cut the single-thread median from 58.93 to 25.16 µs. The Q4 read-only scan took 7.12 µs. This gap and the gains with unchanged weight traffic point to instruction costs and dependencies as the main single-thread limit.
- **Activation reuse.** `tile4` shares two 32-byte loads of x across four rows, reducing logical x loads by 75% for full tiles. It keeps eight accumulators and reduces four rows together. This saved another 1.55 µs on small with one thread. With four threads, shared cache bandwidth and parallel overhead matter too. On large, the simple sequential row walk beat four simultaneous row streams on one thread.
- **Delayed shift.** `row_late` and `late4` mask the upper nibble in place and shift each high accumulator once per row. This didn't reliably beat ordinary unpacking. `prefetch4` adds T0 prefetches 128 weight bytes ahead within each row of `late4`. It gave no consistent benefit.
- **Weight layout.** `pack4` places four rows' 32-byte blocks consecutively for each 64-column step. It retains Q4 size. `expand4` stores both nibbles as separate unsigned bytes, doubling weight storage to 1 or 32 MiB. Both require a separate destination during conversion. Setup timings above measure one conversion into already allocated, touched memory, excluding allocation and initial page faults. On one thread, small expansion needs about **26 uses** to repay 38.38 µs against `tile4`. Large interleaving needs about **137 uses** to repay 2916.66 µs against `row`. These are estimates from unrounded medians, calculated as setup divided by savings per call, rounded up. The small differences make those counts sensitive to noise.
- **Memory limit on large matrices.** The scan XORs all Q4 bytes in four independent vector streams. On one thread it sustained 14.40 GB/s versus 7.25 for the baseline and 12.98 for `pack4`. The optimized kernel approaches the streaming limit. Four-thread `row_late` reached 19.61 GB/s versus 19.15 for the scan, with overlapping quartiles. The scan is a reference point, not a hard ceiling. Doubling traffic with `expand4` pushed runtime to 1659.97 µs. The large four-thread kernels appear bandwidth-bound. Timing alone can't separate every cache, clock and scheduling effect. Hardware performance counters were unavailable (`perf_event_paranoid=4`). Four-thread outliers were substantial, including a 3336.91 µs large `late4` trial. Treat small ranking differences cautiously.
- **Code generation.** GCC 13 produced register copies and stack spills with the tiled dot intrinsic in an early build. The final inline assembly ties each accumulator to its destination and forces VEX. Leaving the encoding unspecified in a trial produced an illegal instruction here. The empty register constraint on each packed load prevents duplicate memory operands. Disassembly of the final `slice` showed VEX dots, shared x loads and no YMM stack spills.

## Exact equivalence and bounds

For a 64-element block starting at column b, byte i encodes u[b+i] = w[i] & 15 and u[b+32+i] = w[i] >> 4 for 0 ≤ i < 32. The usual 16-bit logical shift followed by a byte mask discards all bits entering from the adjacent byte. For each row the scalar result is

```
sum_j (u[j] - 8) * x[j] = sum_j u[j] * x[j] - 8 * sum_j x[j].
```

The rightmost term depends only on x. Every optimized call recomputes it once. VPDPBUSD multiplies unsigned weight bytes by signed activation bytes, summing groups of four into signed 32-bit lanes without saturation. No activation is negated, so -128 is handled directly. The delayed variants use w & 240 = 16 × (w >> 4). Each high lane remains divisible by 16, so arithmetic right shift by four is exact even for negative sums. Packing only rearranges groups or decodes the same u values. Partial tiles retain native rows. Parallel slices start on tile boundaries and write disjoint outputs.

For d ≤ 8192 there are at most 128 blocks. All of the following are absolute bounds, including for partial sums.

| Quantity | Bound |
|---|---:|
| Centered product, block and row | 1024, 65,536 and 8,388,608 |
| Ordinary unsigned-nibble dot update per lane | 4 × 15 × 128 = 7,680 |
| Delayed high update per lane | 4 × 240 × 128 = 122,880 |
| Delayed high lane before shifting | 128 × 122,880 = 15,728,640 |
| Each ordinary low or decoded high lane | 128 × 7,680 = 983,040 |
| Combined lane and complete uncentered reduction | 1,966,080 and 15,728,640 |
| Correction per block and per row | 65,536 and 8,388,608 |
| Conservative bound on final subtraction | 15,728,640 + 8,388,608 = 24,117,248 |

All fit signed int32. The exact centered row range is [-1016d, 1024d], since the smallest product is (-8) × 127. The benchmark's largest possible absolute checksum is bounded by 512 × 32,768 × 8,388,608 = 2^47, safe in int64. No result depends on signed overflow or 16-bit saturation.

## Validation and reproduction

The built-in test passed for all eight kernels at both thread counts, 1536 matrices each, or 24,576 matrix comparisons. Each width from 64 through 8192 in steps of 64 gets 12 cases. These cover every pairing of uniform 0x00 and 0xFF with -128 and 127, 0xF0 and 0x0F with opposite activation halves, alternating extremes, random bytes, unaligned inputs, all tile remainders and fewer rows than workers. Every output word is compared with the supplied scalar `ref_block`. Benchmark inputs also pass full comparisons before and after timing.

AddressSanitizer and UBSan passed the same suite with leak detection disabled because LeakSanitizer couldn't run under tracing. An additional temporary harness passed the supplied `verify.py` Python oracle on 300 block vectors across all kernels and a scalar comparison on a random 32768 × 8192 matrix at both thread counts.

Measured on the Intel N100, four physical cores, shared 2 MiB L2 and 6 MiB L3, Linux 6.8.0-155-generic, GCC 13.3.0. Run from this directory.

```sh
gcc -O3 -std=gnu11 -mavx2 -mavxvnni -mno-avx512f -fopenmp -Wall -Wextra best.c -o /tmp/astra_best
export OMP_PLACES=cores OMP_PROC_BIND=close OMP_DYNAMIC=false
taskset -c 0-3 /tmp/astra_best test
taskset -c 0 /tmp/astra_best 1 21 > /tmp/astra1
taskset -c 0-3 /tmp/astra_best 4 21 > /tmp/astra4
```

`best.c` includes the unchanged `q4dot.c` with its main renamed. This compiles the reference, original `matvec(..., vnni_pre)` and candidates with identical flags. The four-thread baseline calls the original on each contiguous slice, including its block correction pass per worker. Optimized workers share one correction. Each timed four-thread call includes OpenMP entry and synchronization with a warmed team. The benchmark checks singleton CPU affinities and the combined mask (0x1 or 0xf).

The harness uses the supplied seeded generator and shuffles all 11 jobs each trial with Fisher-Yates. Inputs match across thread counts. Each sample averages 512 small or 12 large calls after warmup, using CLOCK_MONOTONIC and including the same output checksum for all matvecs. Setup samples average 128 or 3 conversions respectively. Weight buffers are 64-byte aligned. These are repeated, warm matvecs on synthetic data.

## Existing llama.cpp work

The local llama.cpp checkout at `26cfdc4409cfc67d27be9b71c9de79adaf5f306f` already implements related optimizations. In `ggml/src/ggml-cpu/arch/x86/`, `quants.c` (`ggml_vec_dot_q4_0_q8_0`, line 701) unpacks nibbles and accumulates scaled SIMD results before a final reduction. `repack.cpp` (`gemv_q4_b32_8x8_q8_0_lut_avx`, line 522, called from line 1455) uses interleaved eight-row weights and reuses activation data. The x86 helpers include AVX-VNNI paths. These techniques have precedent. Real Q4_0 × Q8_0 has per-block scales, so the whole-row integer correction and timings here don't transfer directly to that kernel. No novelty or llama.cpp inference speedup is claimed.
