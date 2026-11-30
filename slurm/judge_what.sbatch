#!/bin/bash
#SBATCH --job-name=judge_what
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x_%j.log
# LLM judge of WHAT lines vs the true error descriptions (scripts/judge_what.py). Downloads Qwen3-14B (~30 GB)
# into cache/hf on first use. Usage: sbatch --export=ALL,RUN=results/<run> slurm/judge_what.sbatch  (~20 min)
source slurm/env.sh
set -euo pipefail
: "${RUN:?set RUN=results/<run>}"
python scripts/judge_what.py "${RUN}" --model Qwen/Qwen3-14B
