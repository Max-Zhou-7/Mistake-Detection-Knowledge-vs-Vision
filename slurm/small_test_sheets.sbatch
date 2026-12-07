#!/bin/bash
#SBATCH --job-name=small_test_sheets
#SBATCH --partition=short
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x_%j.log
# Frame sheets for the small test: dish sheets for all 32 test recordings, step sheets for half 2.
# STEPS_ONLY=1 HALF=1: only the step sheets of half 1 (fold 2, docs/small_test.md).
source slurm/env.sh
set -euo pipefail
echo "config: sheets for small test, git=$(git rev-parse --short HEAD)"
[ "${STEPS_ONLY:-0}" = 1 ] || python scripts/small_test_sheets.py dish --out figs/small_test/dish
python scripts/small_test_sheets.py steps --half ${HALF:-2} --out figs/small_test/steps
