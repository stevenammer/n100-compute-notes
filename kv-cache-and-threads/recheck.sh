#!/bin/bash
cd "$(dirname "$0")"; mkdir -p recheck
M=~/models/SmolLM3-3B-Q4_K_M.gguf; B=~/.cache/local-voice-study-20261205/llama-b13006; export LD_LIBRARY_PATH=$B
for round in 1 2; do
 order="f16:f16 q8_0:q8_0 q8_0:q4_0"; [ $round = 2 ] && order="q8_0:q4_0 q8_0:q8_0 f16:f16"
 for kv in $order; do k=${kv%:*}; v=${kv#*:}; sleep 60
  echo "$(date +%T) r$round $kv load=$(cut -d' ' -f1 /proc/loadavg) temp=$(cat /sys/class/thermal/thermal_zone*/temp | sort -n | tail -1)" >> recheck/snaps.txt
  $B/llama-bench -m $M -ngl 0 -t 4 -p 0 -n 64 -d 2048 -ctk $k -ctv $v -r 3 -o jsonl > recheck/r${round}_${k}_${v}.jsonl 2>/dev/null
 done
done
