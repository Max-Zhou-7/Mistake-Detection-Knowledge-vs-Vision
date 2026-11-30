# Sourced by every sbatch script. Keeps all files inside PROJECT_ROOT (see CLAUDE.md, Cluster rules).
# Source it BEFORE `set -u`: /etc/bashrc breaks under set -u.
export PROJECT_ROOT=/projects/MCADS/zilu/ondemand/dev/mistakeDetectionKnowledgeVision
export ENV_PREFIX=$PROJECT_ROOT/envs/mdkv
export HF_HOME=$PROJECT_ROOT/cache/hf
export PIP_CACHE_DIR=$PROJECT_ROOT/cache/pip
export CONDA_PKGS_DIRS=$PROJECT_ROOT/cache/conda_pkgs
export TORCH_HOME=$PROJECT_ROOT/cache/torch
export XDG_CACHE_HOME=$PROJECT_ROOT/cache/xdg
export MPLCONFIGDIR=$PROJECT_ROOT/cache/matplotlib
# rclone (EgoPER from OneDrive): binary and config live in tools/, which is git-ignored. The config holds a
# OneDrive login token: never commit it, never copy it outside PROJECT_ROOT.
export RCLONE_CONFIG=$PROJECT_ROOT/tools/rclone/rclone.conf
export RCLONE_CACHE_DIR=$PROJECT_ROOT/cache/rclone
export PATH=$PROJECT_ROOT/tools/bin:$PATH
mkdir -p "$HF_HOME" "$RCLONE_CACHE_DIR" "$PIP_CACHE_DIR" "$CONDA_PKGS_DIRS" "$TORCH_HOME" "$XDG_CACHE_HOME" "$MPLCONFIGDIR"
source ~/.bashrc
if [ -d "$ENV_PREFIX/conda-meta" ]; then conda activate "$ENV_PREFIX"; fi
