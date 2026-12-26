#!/bin/bash
# Re-runs every proof and test on one core at lowest priority. No timing benchmarks.
set -euo pipefail
cd "$(dirname "$0")"; B=build; mkdir -p $B
LEAN=${LEAN:-$HOME/.elan/bin/lean}; CPU=${CPU:-3}
run(){ nice -n19 taskset -c "$CPU" "$@"; }
F="-O3 -std=gnu11 -march=x86-64 -mno-avx512f -Wall -Wextra -Wno-misleading-indentation"   # same flags as run.sh
# A mutant counts as killed only when the check itself says no. Crashes and tool errors stop the run.
kill_c(){ local out=$1 m=$2 rc=0; shift 2; "$@" > "$out" 2>&1 || rc=$?
  if [ $rc = 0 ]; then echo "SURVIVED: $m"; exit 1; fi
  if [ $rc != 1 ] || ! grep -q '^FAIL ' "$out"; then echo "INVALID (exit $rc, no oracle FAIL): $m"; tail -3 "$out"; exit 1; fi
  echo "killed: $m -> $(grep -m1 '^FAIL ' "$out")"; }
echo "== Lean"
if grep -nE '\b(sorry|admit|native_decide|axiom|bv_decide)\b' proof/Q4Dot.lean proof/Astra.lean; then echo forbidden; exit 1; fi
run "$LEAN" -j1 -o $B/Q4Dot.olean proof/Q4Dot.lean | tee $B/axioms.txt
LEAN_PATH=$B run "$LEAN" -j1 -o $B/Astra.olean proof/Astra.lean | tee -a $B/axioms.txt
if grep -v 'depends on axioms: \[propext, Classical.choice, Quot.sound\]$' $B/axioms.txt; then echo "unexpected Lean output"; exit 1; fi
echo "== intrinsics"; run gcc -O2 -std=gnu11 -Wall -Wextra test/intrin.c -o $B/intrin; run $B/intrin
echo "== Lean definitions vs hardware and vs shipped binary"
run gcc $F q4dot.c -o $B/q4dot; run $B/intrin dump > $B/regs.txt
AF="-O3 -mavx2 -mavxvnni -fopenmp"   # flags documented in astra_best.c
sed 's/^int main(/int astra_main(/' astra_best.c > $B/astra_src.c   # only edit: rename main
abuild(){ run gcc $1 -Wno-misleading-indentation -I. -DSRC="\"../$2\"" test/astra.c -o "$3"; }
abuild "$AF -Wall -Wextra" $B/astra_src.c $B/astra_t; run $B/astra_t dump >> $B/regs.txt; run $B/q4dot vectors > $B/vectors.jsonl
python3 verify.py $B/vectors.jsonl
python3 - $B/vectors.jsonl > $B/vectors.txt <<'PY'
import json,sys
for l in open(sys.argv[1]):
    r=json.loads(l);y=r["y"]
    print(";".join(",".join(map(str,v)) for v in (r["w"],r["x"],[y[k] for k in("scalar","explicit_avx2","avx_vnni","avx2_precomputed","vnni_precomputed")])))
PY
# The Lean model is a tree of closures and evaluates slowly, so replay 16 vectors (4 extreme + 12 random).
head -16 $B/vectors.txt > $B/vectors16.txt
LEAN_PATH=$B run "$LEAN" -j1 --run proof/Conformance.lean $B/regs.txt $B/vectors16.txt
echo "== kernels"; run gcc $F test/kernels.c -o $B/kernels; run $B/kernels
echo "== tested kernel machine code == shipped machine code"
dis(){ objdump -d --no-show-raw-insn "$1" | awk -v f="<$2>:" '$2==f{p=1;next} /^$/{p=0} p' | sed -E 's/^ *[0-9a-f]+:\t//; s/[0-9a-f]+ <([^>+]*)(\+0x[0-9a-f]+)?>/<\1\2>/; s/0x[0-9a-f]+\(%rip\)/RIP(%rip)/; s/\.constprop\.[0-9]+/.constprop/; s/ *# .*$//' | grep -vE '^(data16 |cs )*nop|^xchg +%ax,%ax'; }  # drops alignment padding
for f in ref_block autovec avx2_block vnni_block avx2_pre vnni_pre matvec; do
  dis $B/q4dot $f > $B/a; dis $B/kernels $f > $B/b; [ -s $B/a ] || { echo "no $f"; exit 1; }
  if cmp -s $B/a $B/b; then echo "same  $f ($(wc -l < $B/a) insns)"; else echo "DIFF  $f"; exit 1; fi; done
echo "== ASan/UBSan (small)"; run gcc -O1 -g -std=gnu11 -DSMALL -fsanitize=address,undefined -fno-sanitize-recover=all test/kernels.c -o $B/kernels_san; run $B/kernels_san
echo "== out-of-scope d=8256 must be caught"
for d in 8256; do if run $B/kernels_san $d 5 > $B/oob_$d.txt 2>&1; then echo "not caught"; exit 1; else grep -m1 -E 'runtime error|ERROR: Addr' $B/oob_$d.txt; fi; done
echo "== mutants must fail"
i=0; while IFS= read -r m; do i=$((i+1)); sed "$m" q4dot.c > $B/mut$i.c; cmp -s q4dot.c $B/mut$i.c && { echo "mutant $i no-op"; exit 1; }
  gcc $F -w -DSMALL -DSRC="\"../$B/mut$i.c\"" test/kernels.c -o $B/mut$i
  kill_c $B/mut$i.txt "$m" run $B/mut$i; done <<'M'
s/dpbusd_avx_epi32(z,lo,x0),hi,x1/dpbusd_avx_epi32(z,hi,x0),lo,x1/
s/_mm256_srli_epi16(wp,4),mask)/_mm256_srli_epi16(wp,4),_mm256_set1_epi8(31))/
s/extracti128_si256(a,1)/extracti128_si256(a,0)/
s/_mm256_maddubs_epi16(lo,x0),_mm256_maddubs_epi16(hi,x1)/_mm256_maddubs_epi16(wp,x0),_mm256_maddubs_epi16(hi,x1)/
s/corr\[j\/64\]=8\*a/corr[j\/64]=7*a/
s/for(unsigned k=0;k<64;k++)a+=x\[j+k\]/for(unsigned k=0;k<63;k++)a+=x[j+k]/
s/i\*d\/2+j\/2/i*d\/2+(j\/2\&2047)/
M
echo "== astra_best.c kernels"; run $B/astra_t
echo "== astra tested machine code == normal build; asm dot is VEX-encoded"
run gcc $AF -I. astra_best.c -o $B/astra
for f in run run._omp_fn.0 slice pack._omp_fn.0; do
  dis $B/astra $f > $B/a; dis $B/astra_t $f > $B/b; [ -s $B/a ] || { echo "no $f"; exit 1; }
  if cmp -s $B/a $B/b; then echo "same  $f ($(wc -l < $B/a) insns)"; else echo "DIFF  $f"; exit 1; fi; done
objdump -d $B/astra | awk -F'\t' '/vpdpbusd/{n++; if($2 !~ /^c4/) bad=1} END{print n" vpdpbusd, all VEX"; exit bad||!n}'
echo "== astra ASan/UBSan (small)"
abuild "-O1 -g -mavx2 -mavxvnni -fopenmp -DSMALL -fsanitize=address,undefined -fno-sanitize-recover=all" $B/astra_src.c $B/astra_san
run $B/astra_san
echo "== astra mutants must fail"
i=0; while IFS= read -r m; do i=$((i+1)); sed "$m" $B/astra_src.c > $B/amut.c; cmp -s $B/astra_src.c $B/amut.c && { echo "mutant $i no-op: $m"; exit 1; }
  abuild "$AF -w -DSMALL" $B/amut.c $B/amut
  kill_c $B/amut.txt "$m" run $B/amut; done <<'M'
s/vpdpbusd %2, %1, %0/vpdpbusd %1, %2, %0/
s/vpdpbusd %2/vpdpbusds %2/
s/b\[r\] = _mm256_srai_epi32(b\[r\],4)/b[r] = _mm256_srli_epi32(b[r],4)/
s/if (late) b = _mm256_srai_epi32(b,4)/if (late) b = _mm256_srai_epi32(b,3)/
s/eight = _mm256_set1_epi8(8)/eight = _mm256_set1_epi8(7)/
s/for (size_t j=0; j<d; j+=32) a = dot/for (size_t j=0; j+32<d; j+=32) a = dot/
s/_mm256_hadd_epi32(p,q)/_mm256_hadd_epi32(q,p)/
s/2\*j + r\*32/2*j + (3-r)*32/
s/r\*(d\/2) + j\/2/r*(d\/2) + (j\/2 \& 2047)/
s/w += 4\*stride(k,d)/w += 3*stride(k,d)/
s/w+(size_t)i\*(d\/2),x,d,corr/w+(size_t)(i?i-1:0)*(d\/2),x,d,corr/
s/if (rows != full)/if (0)/
s/begin = (rows\/4\*t\/n)\*4/begin = rows*t\/n/
s/end = t+1 == n ? rows :/end = 0 ? rows :/
M
echo "== wrong Lean models must not prove"
# usage: lm <sed> <expected proof error>. The error must be the expected one, sit outside the edited line, and be no tool error.
lm(){ local m=$1 want=$2 rc=0 n; sed "$m" proof/Astra.lean > $B/AstraMut.lean; cmp -s proof/Astra.lean $B/AstraMut.lean && { echo "no-op: $m"; exit 1; }
  LEAN_PATH=$B run "$LEAN" -j1 $B/AstraMut.lean > $B/AstraMut.txt 2>&1 || rc=$?
  if [ $rc = 0 ]; then echo "SURVIVED: $m"; exit 1; fi
  n=$(diff proof/Astra.lean $B/AstraMut.lean | sed -n '1s/^\([0-9]*\).*/\1/p' || true)
  if [ $rc != 1 ] || ! grep -F 'error:' $B/AstraMut.txt | grep -qF "$want" || grep -q "AstraMut.lean:$n:.*error" $B/AstraMut.txt \
    || grep -qiE 'unknown (identifier|constant|module|namespace)|unexpected (token|identifier|end of input)|maximum recursion|timeout|maxHeartbeats|out of memory|stack overflow|PANIC' $B/AstraMut.txt
  then echo "INVALID (exit $rc, not the expected proof failure): $m"; head -5 $B/AstraMut.txt; exit 1; fi
  echo "rejected: $m -> $want"; }
lm 's/then srai_epi32 b 4 else b/then srai_epi32 b 3 else b/' 'Tactic `rewrite` failed'
lm 's/let t := hadd256 p q/let t := hadd256 q p/' 'omega could not prove the goal'
lm 's/2\*j + r\*32 else/2*j + (3-r)*32 else/' 'Tactic `rewrite` failed'
lm 's/(set1_epi8 8#8) (loadu x (32\*h))) ((d+31)/(set1_epi8 7#8) (loadu x (32*h))) ((d+31)/' 'Type mismatch'
rm -f $B/amut $B/astra_san $B/kernels_san $B/mut[0-9]
echo "EVERYTHING PASSED"
