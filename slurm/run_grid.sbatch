#!/bin/bash
#SBATCH --job-name=grid_vlm
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=02:30:00
#SBATCH --output=logs/%x_%j.log
# Full grid on one manifest: levels 1-5, video + text-only, step named/unnamed from level 3, one question wording.
# Usage: sbatch --export=ALL,WORDING=w1,TASK=pinwheels slurm/run_grid.sbatch   (~1 GPU-hour for Pinwheels)
source slurm/env.sh
set -euo pipefail
: "${WORDING:?set WORDING=w1|w2|w3}" "${TASK:?set TASK, e.g. pinwheels}"
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
python scripts/run_vlm.py \
  --manifest data/captaincook4d/manifests/${TASK}.csv \
  --clip-dir data/captaincook4d/clips \
  --knowledge knowledge/${TASK}.yaml \
  --levels 1 2 3 4 5 --text-only --step-named both --step-style expectation \
  --wording ${WORDING} \
  --model Qwen/Qwen3-VL-8B-Instruct \
  --run-name ${TASK}_qwen3vl8b_${WORDING}_${SLURM_JOB_ID}
