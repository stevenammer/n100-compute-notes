B=$HOME/research/model-eval/bin/vk/llama-b13712; M=$HOME/models/granite-4.1-3b-Q4_K_M.gguf
for round in hybrid cpu hybrid cpu; do
  dev=Vulkan0; [ $round = cpu ] && dev=none
  echo "== $round $(cat /sys/class/thermal/thermal_zone4/temp)"
  $B/llama-bench -m $M -dev $dev -ngl 0 -t 4 -p 512 -n 128 -r 3 2>&1 | grep "^|" | grep -E "pp|tg"
  sleep 30
done
echo DONE
