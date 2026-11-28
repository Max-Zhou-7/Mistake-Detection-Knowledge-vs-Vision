#!/bin/bash
#SBATCH --job-name=build_mdkv
#SBATCH --partition=short
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x_%j.log
# Builds the mdkv env. Run from the repo root: sbatch slurm/build_env.sbatch
ENV_PREFIX=/projects/MCADS/zilu/envs/mdkv
# Keep caches off /home (quota is full).
export CONDA_PKGS_DIRS=/scratch/zhou.zilu/conda_pkgs
export PIP_CACHE_DIR=/scratch/zhou.zilu/pip_cache
mkdir -p "$CONDA_PKGS_DIRS" "$PIP_CACHE_DIR"
# /etc/bashrc breaks under set -u, so source it before strict mode.
source ~/.bashrc
set -euo pipefail
if [ -d "$ENV_PREFIX" ]; then echo "$ENV_PREFIX already exists; refusing to overwrite"; exit 1; fi
conda env create --prefix "$ENV_PREFIX" -f environment.yml
conda activate "$ENV_PREFIX"
pip install -r requirements-gpu.txt
python -c "import torch, transformers; print('torch', torch.__version__, 'cuda build', torch.version.cuda); print('transformers', transformers.__version__)"
