#!/bin/bash
#SBATCH --job-name=smoke_vlm
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x_%j.log
# Smoke test: Qwen3-VL-8B on the 5 pilot clips x knowledge levels 1-5, plus the text-only baseline; from level 3 each clip runs with and without the step named.
# First run downloads the model (~17 GB) into cache/hf.
source slurm/env.sh
set -euo pipefail
nvidia-smi --query-gpu=name,memory.total --format=csv,noheader
python scripts/run_vlm.py \
  --manifest data/captaincook4d/clips/manifest.csv \
  --knowledge knowledge/pinwheels.yaml \
  --levels 1 2 3 4 5 --text-only --step-named both --step-style expectation \
  --model Qwen/Qwen3-VL-8B-Instruct \
  --run-name smoke_pinwheels_qwen3vl8b_${SLURM_JOB_ID}
