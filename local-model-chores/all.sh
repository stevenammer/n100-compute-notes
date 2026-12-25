#!/bin/bash
cd "$(dirname "$0")"; M=~/models; N=models
: > results.jsonl; : > peaks.jsonl
sha256sum tasks.py run.py PLAN.md > preregistered.sha256
for p in lfm3-qad:$N/LFM3-1.7B-QAD-Q4_0.gguf lfm3-q4km:$M/LFM3-1.7B-Q4_K_M.gguf qwen-0.8b:$M/Qwen3.5-0.8B-Q4_K_M.gguf qwen-2b:$M/Qwen3.5-2B-Q4_K_M.gguf lfm25-2.6b:$M/LFM2.5-2.6B-QAD-Q4_0.gguf granite-3b:$M/granite-4.1-3b-Q4_K_M.gguf gemma-e2b:$M/gemma-4-E2B_q4_0-it.gguf lfm25-8b:$M/LFM2.5-8B-A1B-Q4_K_M.gguf; do
  python3 run.py "${p%%:*}" "${p#*:}" || echo "FAILED ${p%%:*}"; sleep 20
done
T=$N/LFM3-1.7B-QAD-Q4_0.gguf
F="--spec-type draft-dflash2 --spec-draft-model $N/LFM3-1.7B-DFlash2-Q4_0.gguf --spec-draft-n-max 15"
S="--spec-type draft-dspark --spec-draft-model $N/LFM3-1.7B-DSpark-Q4_0.gguf --spec-draft-n-max 7"
for r in fwd rev; do
  if [ $r = fwd ]; then O="plain dflash2 dspark"; else O="dspark dflash2 plain"; fi
  for c in $O; do case $c in plain) A="";; dflash2) A="$F";; dspark) A="$S";; esac
    python3 run.py "spec-$c-$r" "$T" $A || echo "FAILED spec-$c-$r"; sleep 20
  done
done
echo ALLDONE
