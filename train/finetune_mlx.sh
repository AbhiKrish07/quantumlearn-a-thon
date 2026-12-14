#!/usr/bin/env bash
# Fine-tune a small local model for the agent's three structured JSON tasks, then serve it.
# Needs Apple Silicon:  pip install mlx-lm
set -e; cd "$(dirname "$0")"
BASE=${BASE:-Qwen/Qwen2.5-1.5B-Instruct}

python3 make_dataset.py 1000                                   # simulator-verified data -> data/{train,valid,eval}.jsonl
python3 eval_mlx.py "$BASE" - 60 | tee eval_base.json           # baseline before training
python3 -m mlx_lm lora --model "$BASE" --train --data data --iters 700 --batch-size 4 --num-layers 16 \
        --learning-rate 1e-4 --max-seq-length 2048 --adapter-path adapters --steps-per-eval 100 --val-batches 8 --save-every 350
python3 eval_mlx.py "$BASE" adapters 60 | tee eval_tuned.json   # same eval after training
python3 -m mlx_lm fuse --model "$BASE" --adapter-path adapters --save-path fused

# Serve it (the app auto-detects it on port 8081 and uses it for JSON-producing steps):
#   python3 -m mlx_lm server --model train/fused --port 8081
