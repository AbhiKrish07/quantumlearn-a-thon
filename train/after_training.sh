#!/usr/bin/env bash
# Waits for the running LoRA job, then evaluates base vs tuned on the SAME held-out examples and fuses the weights.
cd "$(dirname "$0")/.."
BASE=Qwen/Qwen2.5-1.5B-Instruct
while pgrep -f "mlx_lm lora" > /dev/null; do sleep 10; done
echo "training finished"; ls train/adapters
python3 train/eval_mlx.py "$BASE" - 40 > train/eval_base.json 2> train/eval_base.err
python3 train/eval_mlx.py "$BASE" train/adapters 40 > train/eval_tuned.json 2> train/eval_tuned.err
python3 -m mlx_lm fuse --model "$BASE" --adapter-path train/adapters --save-path train/fused > train/fuse.log 2>&1
echo "ALL DONE"; cat train/eval_base.json train/eval_tuned.json
