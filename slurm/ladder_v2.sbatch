#!/bin/bash
#SBATCH --job-name=ladder_v2
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x_%j.log
# Ladder version 2 (scripts/ladder_v2.py, docs/ladder_v2_design.md): questions -> VLM answers -> comparison ->
# coverage, then the WHAT judge. Usage: sbatch --export=ALL,TASK=pinwheels[,QUESTIONS=<yaml>] slurm/ladder_v2.sbatch
# (~1 GPU-hour for Pinwheels: ~1,000 video answers, 792 comparisons, 67 coverage checks, the judge)
source slurm/env.sh
set -euo pipefail
: "${TASK:?set TASK, e.g. pinwheels}"
RUN=results/ladder_v2_${TASK}_${SLURM_JOB_ID}
M=data/captaincook4d/manifests/${TASK}.csv
mkdir -p ${RUN}
# Questions: generated here unless QUESTIONS points at an existing file (e.g. one already checked by hand).
if [ -n "${QUESTIONS:-}" ]; then
  cp "${QUESTIONS}" ${RUN}/state_questions.yaml
else
  python scripts/ladder_v2.py questions --knowledge knowledge/${TASK}.yaml --out ${RUN}/state_questions.yaml
fi
Q=${RUN}/state_questions.yaml
python scripts/ladder_v2.py answer --run ${RUN} --manifest ${M} --clip-dir data/captaincook4d/clips --questions ${Q}
python scripts/ladder_v2.py compare --run ${RUN} --manifest ${M} --knowledge knowledge/${TASK}.yaml --questions ${Q}
python scripts/ladder_v2.py coverage --run ${RUN} --manifest ${M} --questions ${Q}
python scripts/judge_what.py ${RUN} --manifest ${M} --model Qwen/Qwen3-14B
echo "done: ${RUN}"
