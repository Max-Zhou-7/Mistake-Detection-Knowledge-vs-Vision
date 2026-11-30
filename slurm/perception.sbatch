#!/bin/bash
#SBATCH --job-name=perception
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x_%j.log
# Perception questions (scripts/run_perception.py), video + text-only. Usage: sbatch --export=ALL,TASK=pinwheels
# slurm/perception.sbatch   (~15 GPU-minutes for Pinwheels: 291 items x 2 conditions)
source slurm/env.sh
set -euo pipefail
: "${TASK:?set TASK, e.g. pinwheels}"
python scripts/run_perception.py \
  --manifest data/captaincook4d/manifests/${TASK}.csv \
  --clip-dir data/captaincook4d/clips \
  --questions labels/perception_questions.csv --text-only \
  --model Qwen/Qwen3-VL-8B-Instruct \
  --run-name perception_${TASK}_qwen3vl8b_${SLURM_JOB_ID}
