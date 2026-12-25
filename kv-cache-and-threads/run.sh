#!/bin/bash
set -u
cd ~/research/compute-amplification/ab1
M=~/models/SmolLM3-3B-Q4_K_M.gguf
B=~/.cache/local-voice-study-20261205/llama-b13006
export LD_LIBRARY_PATH=$B
sha256sum $M $B/llama-bench > hashes.txt
snap(){ echo "$(date +%T) $1 load=$(cut -d' ' -f1 /proc/loadavg) avail=$(awk '/MemAvail/{print $2}' /proc/meminfo) swapfree=$(awk '/SwapFree/{print $2}' /proc/meminfo) bat=$(cat /sys/class/power_supply/BAT*/capacity) temp=$(cat /sys/class/thermal/thermal_zone*/temp | sort -n | tail -1)" >> snaps.txt; }
snap start
$B/llama-bench -m $M -ngl 0 -t 1,2,3,4 -p 512 -n 128 -r 5 -o jsonl > threads.jsonl 2> threads.err; snap threads
for kv in "f16 f16" "q8_0 q8_0" "q8_0 q4_0" "q4_0 q4_0"; do set -- $kv
 $B/llama-bench -m $M -ngl 0 -t 4 -p 512 -n 64 -d 0,2048 -ctk $1 -ctv $2 -r 3 -o jsonl > kv_$1_$2.jsonl 2> kv_$1_$2.err; snap kv_$1_$2
done
echo DONE >> snaps.txt
