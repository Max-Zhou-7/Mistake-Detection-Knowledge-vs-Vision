#!/bin/bash
#SBATCH --job-name=build_mdkv
#SBATCH --partition=short
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x_%j.log
# Builds the mdkv env at $PROJECT_ROOT/envs/mdkv. Run from the repo root: sbatch slurm/build_env.sbatch
source slurm/env.sh   # sets ENV_PREFIX and the cache dirs, all inside PROJECT_ROOT
set -euo pipefail
if [ -d "$ENV_PREFIX" ]; then echo "$ENV_PREFIX already exists; refusing to overwrite"; exit 1; fi
conda env create --prefix "$ENV_PREFIX" -f environment.yml
conda activate "$ENV_PREFIX"
pip install -r requirements-gpu.txt
python -c "import torch, transformers; print('torch', torch.__version__, 'cuda build', torch.version.cuda); print('transformers', transformers.__version__)"
