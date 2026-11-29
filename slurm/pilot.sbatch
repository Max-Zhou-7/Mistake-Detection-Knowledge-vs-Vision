#!/bin/bash
#SBATCH --job-name=pilot_cc4d
#SBATCH --partition=short
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=01:00:00
#SBATCH --output=logs/%x_%j.log
# Pilot: download 3 GoPro 360p recordings (~120 MB), cut 5 step clips, save frame sheets to figs/pilot.
source slurm/env.sh
set -euo pipefail
echo "config: dataset=captaincook4d stream=gopro_360p clips=configs/pilot_clips.csv frames=8 git=$(git rev-parse --short HEAD)"
python scripts/download_captaincook4d.py --stream gopro_360p --recordings 10_6 10_50 10_31
ffprobe -v error -select_streams v:0 -show_entries stream=width,height,r_frame_rate:format=duration -of csv=p=0 data/captaincook4d/gopro_360p/10_6.mp4
python scripts/extract_clips.py --clips configs/pilot_clips.csv --frames 8 --figs figs/pilot
cat data/captaincook4d/clips/manifest.csv
