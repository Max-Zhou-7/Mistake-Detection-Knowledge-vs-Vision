#!/bin/bash
#SBATCH --job-name=prep_pinwheels
#SBATCH --partition=short
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x_%j.log
# Download all 12 Pinwheels GoPro 360p recordings (~0.84 GB) and cut the 198 single-step clips.
source slurm/env.sh
set -euo pipefail
echo "config: dataset=captaincook4d activity=10 stream=gopro_360p clips=configs/pinwheels_clips.csv git=$(git rev-parse --short HEAD)"
RECS=$(python -c "import csv; print(' '.join(sorted({r['recording_id'] for r in csv.DictReader(open('configs/pinwheels_clips.csv'))})))")
python scripts/download_captaincook4d.py --stream gopro_360p --recordings $RECS
for f in data/captaincook4d/gopro_360p/10_*.mp4; do
  echo "$(basename $f) $(ffprobe -v error -show_entries format=duration -of csv=p=0 $f)"
done
python scripts/extract_clips.py --clips configs/pinwheels_clips.csv --manifest-out data/captaincook4d/manifests/pinwheels.csv
python -c "import csv; r=list(csv.DictReader(open('data/captaincook4d/manifests/pinwheels.csv'))); print(len(r),'clips,',sum(x['has_error']=='1' for x in r),'mistaken')"
