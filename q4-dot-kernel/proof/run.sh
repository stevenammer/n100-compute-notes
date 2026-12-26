#!/bin/sh
set -eu
cd "$(dirname "$0")"
mkdir -p output
{
  date -u +%FT%TZ
  uname -m
  gcc --version | head -1
  uname -r
  grep -m1 '^model name' /proc/cpuinfo
  grep -m1 '^flags' /proc/cpuinfo
  grep -E '^(MemTotal|MemAvailable)' /proc/meminfo
  python3 -c 'import os; print("allowed_cpu_ids", sorted(os.sched_getaffinity(0)))'
  echo 'Synthetic allocated matrices only; no model, no target hardware claim.'
} > output/environment.txt
gcc -O3 -std=gnu11 -march=x86-64 -mno-avx512f -Wall -Wextra q4dot.c -o output/q4dot
sha256sum q4dot.c verify.py run.sh output/q4dot > output/hashes.txt
objdump -d output/q4dot > output/assembly.txt
output/q4dot vectors > output/vectors.jsonl
python3 verify.py output/vectors.jsonl > output/oracle.txt
# Negative: one deliberately flawed Python oracle input, independently caught.
python3 - <<'PY'
import json
p="output/vectors.jsonl";rows=[json.loads(s) for s in open(p)];k=next(iter(rows[0]["y"]));rows[0]["y"][k]+=1
with open("output/mutant.jsonl","w") as f:
 for r in rows: f.write(json.dumps(r)+"\n")
PY
if python3 verify.py output/mutant.jsonl > output/mutant_receipt.txt 2>&1; then echo "negative control escaped"; exit 5; fi
sed "s/))-correction;/))-correction+1;/" q4dot.c > output/q4dot_broken.c
gcc -O3 -std=gnu11 -march=x86-64 -mno-avx512f output/q4dot_broken.c -o output/q4dot_broken
output/q4dot_broken vectors > output/broken_impl.jsonl
if python3 verify.py output/broken_impl.jsonl > output/broken_impl_receipt.txt 2>&1; then echo "negative implementation escaped"; exit 5; fi
output/q4dot 2048 512 5 > output/small.csv
output/q4dot 8192 4096 5 > output/large.csv
python3 - <<'PY' > output/median.txt
import csv,statistics,collections
for f in ["small","large"]:
 rows=collections.defaultdict(list)
 for r in csv.DictReader(open("output/"+f+".csv")):rows[r["kernel"]].append(float(r["seconds"]))
 print(f)
 for k,v in rows.items():print(k,"median_ms",round(1000*statistics.median(v),3),"min",round(1000*min(v),3),"max",round(1000*max(v),3))
PY
cat output/oracle.txt output/mutant_receipt.txt output/broken_impl_receipt.txt output/median.txt
