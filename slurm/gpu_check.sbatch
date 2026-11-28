#!/bin/bash
#SBATCH --job-name=gpu_check
#SBATCH --partition=gpu
#SBATCH --gres=gpu:a100:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:10:00
#SBATCH --output=logs/%x_%j.log
# Short check that torch in mdkv sees a GPU. Run from the repo root.
# /etc/bashrc breaks under set -u, so source it before strict mode.
source ~/.bashrc
set -euo pipefail
conda activate /projects/MCADS/zilu/envs/mdkv
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv
python -c "import torch; assert '+cu126' in torch.__version__, torch.__version__; print('torch', torch.__version__); print('cuda available', torch.cuda.is_available()); print('device', torch.cuda.get_device_name(0)); x=torch.randn(1024,1024,device='cuda'); print('matmul ok', (x@x).sum().item() is not None)"
