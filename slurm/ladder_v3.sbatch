#!/bin/bash
#SBATCH --job-name=ladder_v3
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=01:30:00
#SBATCH --output=logs/%x_%j.log
# Ladder version 3 (scripts/ladder_v3.py) with Qwen3-14B, then the WHAT judge on its answers.
# Usage: sbatch --export=ALL,TASK=pinwheels,PERC=results/perception_pinwheels_qwen3vl8b_12244768 slurm/ladder_v3.sbatch
# (~40 GPU-minutes for Pinwheels: 180 clips x 3 levels x 2 conditions, plus the judge)
source slurm/env.sh
set -euo pipefail
: "${TASK:?set TASK}" "${PERC:?set PERC=results/<perception run>}"
RUN=ladder_v3_${TASK}_qwen3_14b_${SLURM_JOB_ID}
python scripts/ladder_v3.py --perception "${PERC}" --manifest data/captaincook4d/manifests/${TASK}.csv \
  --knowledge knowledge/${TASK}.yaml --levels 3 4 5 --model Qwen/Qwen3-14B --run-name ${RUN}
python scripts/judge_what.py results/${RUN} --manifest data/captaincook4d/manifests/${TASK}.csv \
  --model Qwen/Qwen3-14B --conditions perc_model perc_true
