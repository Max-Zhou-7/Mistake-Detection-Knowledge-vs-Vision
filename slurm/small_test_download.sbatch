#!/bin/bash
#SBATCH --job-name=small_test_dl
#SBATCH --partition=short
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=03:00:00
#SBATCH --output=logs/%x_%j.log
# Download the GoPro 360p recordings of Microwave Egg Sandwich (activity 1) and Sauted Mushrooms (activity 20),
# all 32 listed in labels/small_test_split.csv (~3.25 GB).
source slurm/env.sh
set -euo pipefail
echo "config: dataset=captaincook4d stream=gopro_360p split=labels/small_test_split.csv git=$(git rev-parse --short HEAD)"
RECS=$(python -c "import csv; print(' '.join(r['recording_id'] for r in csv.DictReader(open('labels/small_test_split.csv')) if r['activity_id'] in ('1','20')))")
python scripts/download_captaincook4d.py --stream gopro_360p --recordings $RECS
for r in $RECS; do echo "$r $(ffprobe -v error -show_entries format=duration -of csv=p=0 data/captaincook4d/gopro_360p/$r.mp4)"; done
du -sh data/captaincook4d/gopro_360p
