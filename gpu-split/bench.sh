B=$HOME/research/model-eval/bin/vk/llama-b13712; M=$HOME/models/granite-4.1-3b-Q4_K_M.gguf
for round in cpu:none gpu:Vulkan0 gpu:Vulkan0 cpu:none; do
  dev=${round#*:}; ngl=99; [ $dev = none ] && ngl=0
  echo "== ${round%:*} $(cat /sys/class/thermal/thermal_zone4/temp)"
  $B/llama-bench -m $M -dev $dev -ngl $ngl -t 4 -p 512 -n 128 -r 3 2>&1 | grep "^|"
  sleep 30
done
