# Faster versions of the same kernel

A Codex model (Astra) wrote `best.c`; see `REPORT.md`. I reran it on the same N100: all exact-answer tests passed, and one core measured about 2.5x (small matrix) and 1.6 to 1.7x (large) over `vnni_precomputed`.

Still a synthetic kernel. No AI model got faster from it, and llama.cpp already uses related techniques. Equivalence proofs are in `../proof/` (a model of the code is proven; the compiled program is tested, not proven).

    gcc -O3 -std=gnu11 -mavx2 -mavxvnni -mno-avx512f -fopenmp best.c -o best && ./best test
