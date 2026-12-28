# Faster versions of the same kernel

A Codex model (Astra) wrote `best.c`; see `REPORT.md`. Its own runs (`trials.csv`) on one core are 2.3 to 2.7 times faster than `vnni_precomputed` on the small matrix. On the large one six of the seven are 1.7 to 1.8 times faster and the seventh, `expand4`, gained nothing (1.01). I reran it on the same N100: all exact-answer tests passed, and I saw about 2.5 and 1.6 to 1.7. I didn't keep that rerun's rows.

Still a synthetic kernel. No AI model got faster from it, and llama.cpp already uses related techniques. Equivalence proofs are in `../proof/` (a model of the code is proven; the compiled program is tested, not proven).

    gcc -O3 -std=gnu11 -mavx2 -mavxvnni -mno-avx512f -fopenmp best.c -o best && ./best test
