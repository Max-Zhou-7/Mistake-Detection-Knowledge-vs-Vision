#!/bin/bash
#SBATCH --job-name=subgoal_gen
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=03:00:00
#SBATCH --output=logs/%x_%j.log
# Essential-condition lists (scripts/generate_subgoals.py, docs/subgoal_prediction_plan.md) with Qwen3-14B,
# greedy, from task graphs only. Loading the model from /projects took ~50 min in job 12443351, hence 3 h.
# Usage:
#   sbatch --export=ALL,TAG=dev,PROMPTS="prompts/subgoal_generator_v2.txt",RECIPES="pinwheels:Pinwheels" slurm/generate_subgoals.sbatch
# MISTAKES_DIR (optional, Method B prompts): folder with <recipe>_half<h>_mistakes.txt, e.g. knowledge.
# MISTAKES_HALVES (optional, two-fold small test): e.g. "1 2"; one list per half, stems end __fromhalf<h>.
# RECIPES: space-separated <task graph name>:<dish name>, '_' in the dish name stands for a space.
source slurm/env.sh
set -euo pipefail
: "${TAG:?set TAG, e.g. dev or test}" "${PROMPTS:?set PROMPTS}" "${RECIPES:?set RECIPES}"
RUN=results/subgoal_gen_${TAG}_${SLURM_JOB_ID}
python scripts/generate_subgoals.py --recipes ${RECIPES} --prompts ${PROMPTS} --run-dir ${RUN} ${MISTAKES_DIR:+--mistakes-dir ${MISTAKES_DIR}} ${MISTAKES_HALVES:+--mistakes-halves ${MISTAKES_HALVES}} || echo "generation had failures"
python scripts/check_subgoal_list.py ${RUN}/*_conditions.yaml || true
echo "done: ${RUN}"
