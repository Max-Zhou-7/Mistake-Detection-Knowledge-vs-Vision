#!/bin/bash
#SBATCH --job-name=subgoal_gen
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x_%j.log
# Essential-condition lists (scripts/generate_subgoals.py, docs/subgoal_prediction_plan.md) with Qwen3-14B,
# greedy, from task graphs only. Usage:
#   sbatch --export=ALL,TAG=dev,PROMPT=prompts/subgoal_generator_v1.txt,RECIPES="pinwheels:Pinwheels" slurm/generate_subgoals.sbatch
# RECIPES: space-separated <task graph name>:<dish name>, '_' in the dish name stands for a space.
source slurm/env.sh
set -euo pipefail
: "${TAG:?set TAG, e.g. dev or test}" "${PROMPT:?set PROMPT}" "${RECIPES:?set RECIPES}"
RUN=results/subgoal_gen_${TAG}_${SLURM_JOB_ID}
mkdir -p ${RUN}
for pair in ${RECIPES}; do
  recipe=${pair%%:*}; dish=${pair#*:}; dish=${dish//_/ }
  python scripts/generate_subgoals.py --recipe "${recipe}" --dish "${dish}" --prompt "${PROMPT}" --run-dir ${RUN}
  python scripts/check_subgoal_list.py ${RUN}/${recipe}_conditions.yaml || true
done
echo "done: ${RUN}"
