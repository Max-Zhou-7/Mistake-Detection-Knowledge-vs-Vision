#!/bin/bash
#SBATCH --job-name=small_test_b
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=64G
#SBATCH --time=03:00:00
#SBATCH --output=logs/%x_%j.log
# Method B for the small test (docs/small_test.md), with the frozen prompt (tag subgoal-b-frozen):
#  1. determinism check: rerun the Pinwheels dev input; raw text must be byte-identical to DEV_RUN's.
#  2. B lists for both test recipes and both folds (__fromhalf1, __fromhalf2).
# Usage: sbatch --export=ALL,DEV_RUN=results/subgoal_gen_bdev_12463701 slurm/small_test_b_lists.sbatch
source slurm/env.sh
set -euo pipefail
: "${DEV_RUN:?set DEV_RUN}"
P=prompts/subgoal_generator_b_v1.txt
RUN=results/small_test_b_${SLURM_JOB_ID}
echo "config: prompt=${P} git=$(git rev-parse --short HEAD) tag=$(git describe --tags --exact-match 2>/dev/null || echo none)"
python scripts/generate_subgoals.py --recipes pinwheels:Pinwheels --prompts ${P} --run-dir ${RUN}/determinism \
    --mistakes-dir knowledge
S=pinwheels__subgoal_generator_b_v1_raw.txt
if cmp -s ${DEV_RUN}/${S} ${RUN}/determinism/${S}; then echo "DETERMINISM OK: raw byte-identical"; else echo "DETERMINISM FAILED"; fi
python scripts/generate_subgoals.py --recipes microwaveeggsandwich:Microwave_Egg_Sandwich sautedmushrooms:Sauted_Mushrooms \
    --prompts ${P} --run-dir ${RUN}/lists --mistakes-dir knowledge --mistakes-halves 1 2
python scripts/check_subgoal_list.py ${RUN}/lists/*_conditions.yaml || true
echo "done: ${RUN}"
