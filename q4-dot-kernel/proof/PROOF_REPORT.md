# Kernel equivalence: proof report

Part 1 covers `q4dot.c`. Part 2 covers the faster kernels in `astra_best.c`.

# Part 1: q4dot.c

**Verdict: established for the stated scope, with one gap closed by testing instead of proof.**
For every weight byte, every int8 `x` including -128, every `d` that is a multiple of 64 up to 8192, and up to 32768 rows, a Lean model of each SIMD variant returns exactly the scalar result. The step from that model to the compiled C is tested, not proven.

**No wrong-result bug was found in scope.** `q4dot.c` was not changed.

## Problems and undocumented preconditions

1. **`matvec` overruns its stack array if called with `d > 8192`.** `corr[128]` has no check inside `matvec`; only `main` guards it. Proven for every `d > 8192` (`corr_overflows_past_8192`) and reproduced at `d=8256`: UBSan reports `index 128 out of bounds for type 'int [128]'`. `main` rejects this input (exit 2), so it only affects someone reusing `matvec`.
2. **`matvec` also assumes `d % 64 == 0`.** From the source, a partial last block still reads a full 64 activations and 32 weight bytes. Only `main` checks this. I did not run this case.
3. **The precomputed kernels are only correct when `correction == 8 * sum(x[0..63])` for that same block.** Any other value gives a wrong answer (`precomputed_needs_exact_corr`). The source does not say so.
4. **The header comment's bounds are incomplete.** The 65536 block bound is for the centred sum. The precomputed kernels hold an uncentred sum that reaches 122880, and their int16 add reaches 7680, not 3840. Both are safe.
5. **The bundled check is weaker than it looks.** `verify.py` passes if a kernel is missing from the output, which is what happens on a CPU without AVX-VNNI. Its 300 vectors also never reach the extremes (measured maxima are in the table below).

| Quantity | Largest in the 300 vectors | True worst case |
|---|---|---|
| Uncentred block sum | 13562 | 122880 |
| Centred block sum | 7372 | 65536 |
| int16 sum of two maddubs lanes | 4685 | 7680 |

## Verdict per property

"Proven" means proven in Lean about the model in `proof/Q4Dot.lean`.

| Property | Verdict | Lean theorem | Also tested in C |
|---|---|---|---|
| Offset correction: sum (u-8)x = sum u*x - 8*sum x | Proven | `offset_correction` | yes |
| `maddubs` never saturates; pair is in [-3840, 3810] | Proven, bound is attained | `maddubs_no_sat`, `maddubs_bound_tight` | all 2^32 operand pairs of a word lane |
| int16 add of two `maddubs` results is in [-7680, 7620] | Proven | `add16_no_wrap` | add and sub: all 2^32 word pairs |
| Nibble split (16-bit shift, then mask) | Proven | `lo_nib`, `hi_nib` | all 65536 words in all 16 lanes |
| Layout: byte j low nibble with x[j], byte j high nibble with x[j+32] | Proven | `rawLane_sum`, `hsum_ofInt` | 64 positions x 16 nibbles x 256 activations |
| Each block kernel equals scalar | Proven | `block_equiv` | 2M adversarial and 10M random blocks |
| int32 accumulation: no C int overflow in blocks, `corr`, or rows | Proven; row total is at most 8388608 in magnitude | `matvec_correct` | full 32768 x 8192, random and both worst cases |
| `corr[128]` is large enough and initialised before use | Proven for d <= 8192, **refuted above** | `initCorr_ok`, `corr_overflows_past_8192` | every d from 64 to 8192 in steps of 64 |
| Loads stay inside `w` and `x` | Proven (index arithmetic) | `loads_in_bounds` | guard pages on both sides of `w`, `x`, `out` |
| `matvec` with any variant equals `matvec` with scalar | Proven | `all_variants_equal_scalar` | yes |

The arithmetic has room beyond the current limit: int32 row totals are safe for any `d` below 2^21. The array size sets the 8192 limit, not overflow.

Axioms used by each of the 12 printed theorems: `propext`, `Classical.choice`, `Quot.sound` (Lean's standard three). There is no `sorry`, `native_decide`, `bv_decide` or Mathlib.

## Proven, tested, assumed

**Proven** about the Lean model. The model writes registers as bytes, spells out saturation and wraparound, and treats int32 overflow, a bad `corr` index, or an uninitialised `corr` read as failure.

**Tested only** (the gap between model and compiled C):
- **Intrinsic meaning.** I wrote the definitions from Intel's pseudocode, then compared the main ones with Intel's published Intrinsics Guide data: maddubs, dpbusd, madd, hadd, srli, extracti128, add_epi16, sub_epi32. The multiply, add/sub-16 and nibble tests are exhaustive as shown above. `dpbusd` is exhaustive per single byte pair, plus 20M random registers and wrap edges, since its full input space is too large. The remaining 32-bit operations had 20M random or edge registers.
- **The Lean definitions themselves.** 2600 register results from this CPU match the Lean intrinsics. 16 of the 300 `q4dot vectors` cases match all five Lean kernels.
- **The compiled code.** The tests include the real `q4dot.c`, built with the flags in `run.sh`. The disassembly of all six kernels and `matvec` matches the normal `q4dot` binary, ignoring alignment padding. ASan and UBSan runs are clean in scope.
- **The tests can fail.** Seven deliberately broken versions of the source were all caught.
- **`autovec_avx2`.** Its source is the same as scalar, so there is nothing separate to prove. Its compiled code is tested only.

**Assumed:**
- My line-by-line transcription of the C into Lean is faithful. This was done by hand.
- GCC 13.3 compiles correctly beyond what the tests exercised, and other compilers or flags would need a re-run.
- The CPU behaves the same on untested inputs. Only this machine was used.
- The Lean kernel is sound.
- Callers pass valid buffers of the sizes `main` allocates.

# Part 2: astra_best.c

**Verdict: `row`, `row_late`, `tile4`, `late4` and `pack4` equal the scalar reference in the same scope** (any weight byte, any int8 `x`, `d` a multiple of 64 up to 8192, up to 32768 rows), for any thread count from 1 up to 2^19 - 1. Proven for the Lean model in `proof/Astra.lean`; the link to the compiled C is tested. **No wrong-result bug was found**, and the file was not changed.

- `prefetch4` is covered by the `late4` proof, because a prefetch does not change results.
- `expand4` is tested only. It is not modelled in Lean.
- `run` with the baseline kernel (`vnni_precomputed`) on several threads is tested only. Part 1 proves its single-thread `matvec`.

## Preconditions worth knowing

1. **`d` must be a multiple of 64 and at most 8192.** The source comment says this, but nothing enforces it.
2. **The late kernels depend on int32 room.** They keep the high nibble multiplied by 16 and divide by 16 at the end. That is exact only while the scaled lane fits in int32, unlike the shift-first kernels, whose accumulators can wrap harmlessly. The scaled lane is at most 15728640 at `d=8192`. By the same bound (hand arithmetic, not a Lean theorem) it could overflow from `d=1118528`.
3. **`pack4` and `expand4` need a buffer produced by `pack` for the same kernel, `rows` and `d`.** Passing native weights gives wrong answers with no error.
4. **Buffers must not overlap, and `nt` must be at least 1.** The first is in the source comment; the second is not.

## Verdict per property

| Property | Verdict | Lean theorem | Also tested in C |
|---|---|---|---|
| Accumulating a whole row before reducing | Proven | `acc_lane`, `lanes`, `row_ok` | every d, random and 6 extreme patterns |
| One shared correction for all rows | Proven | `correction_ok`, `row_offset` | yes |
| Late high nibble: times 16, then exact shift | Proven in scope | `hiNib_late`, `srai_exact` | yes |
| Four-row reduction puts each total in the right `y` | Proven | `finish_ok` | yes |
| Tiling, pointer steps, 0 to 3 leftover rows, no stray writes to `y` | Proven | `tile_ok`, `tiles_ok`, `slice_ok` | rows 1 to 41, guard pages |
| `pack` layout, leftover copy, no stray writes | Proven, any tile order | `packTile_ok`, `pack_holds`, `pack_frame` | byte-by-byte layout check |
| Thread slices cover every row once, with no overlap | Proven | `slices_cover`, `slices_disjoint` | 1 to 9 threads; formula for 1 to 64 |
| Slice products do not wrap `unsigned` | Proven | `slicing_no_wrap` | no |
| Weight loads stay inside a tile | Proven | `tile_loads_in_bounds` | guard pages |
| `run` equals scalar `matvec` | Proven, any thread finishing order | `native_equals_scalar`, `pack4_equals_scalar` | yes, including 32768 x 8192 |

All 18 printed theorems use only `propext`, `Classical.choice` and `Quot.sound`. No `sorry`, `native_decide` or `bv_decide`.

## Inline assembly (reviewed and tested, not proven)

`dot` is modelled as Intel's VPDPBUSD. That link rests on:
- **Operand order.** In AT&T syntax `%2` is the signed input and `%1` the unsigned one, which matches the call sites. Swapping them is one of the mutants caught.
- **Constraints.** `"+x"` marks the accumulator as read and written. No early-clobber is needed because one instruction reads all its inputs before writing. It touches no memory or flags. `"x"` limits it to registers the VEX encoding can reach.
- **Tests.** Every (u8, s8) pair at all 32 positions, 5M random registers, a wraparound edge, and one register used for all three operands.
- **Encoding.** Every `vpdpbusd` in the normal build is VEX-encoded.
- **Limit.** It needs GCC's default AT&T syntax; building the test with `-masm=intel` fails at assembly.

## Tested or assumed

- **Machine code.** Tests ran on the real source, built with its documented flags. The code for `run`, its thread body, `slice` and the `pack` body matches a normal build.
- **Lean definitions.** 1000 register results from this CPU (asm dot, andnot, srai, 256-bit hadd, `finish`) match them.
- **The checks can fail.** 14 broken versions of the C were caught, and 4 broken versions of the Lean model were rejected by the proofs.
- **Threads.** All tests were pinned to one core, so threads never ran truly in parallel here. Freedom from races rests on the no-overlap proof plus the assumption that OpenMP runs each thread's part once.
- **Assumed.** As in Part 1: hand transcription, GCC 13.3, this CPU, the Lean kernel, valid buffers.

# Re-running (both parts)

```
verify_all.sh
```

It runs on one core at lowest priority and ends with `EVERYTHING PASSED`. Set `CPU=n` to choose the core (default 3). It runs no timing benchmarks, and I did not run `run.sh` because that one does. Output goes to `build/`.

Proofs only (Lean 4.37.1), from this directory:

```
~/.elan/bin/lean -o build/Q4Dot.olean proof/Q4Dot.lean
LEAN_PATH=build ~/.elan/bin/lean proof/Astra.lean
```

| File | Purpose |
|---|---|
| `proof/Q4Dot.lean` | Model and proofs |
| `proof/Conformance.lean` | Replays real CPU results through the Lean definitions |
| `proof/Astra.lean` | Model and proofs for `astra_best.c` |
| `test/astra.c` | Tests for `astra_best.c` |
| `test/intrin.c` | Intrinsic tests |
| `test/kernels.c` | Kernel, layout, `matvec` and guard-page tests |
| `verify_all.sh` | Runs everything, including the mutants |
