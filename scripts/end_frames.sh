#!/bin/bash
# Full-size (360p) frames near the end of each recording, for labeling dish_ok in the small test:
# at the end of the last performed step, and 1 s before the end of the video.
# Usage (compute node): bash scripts/end_frames.sh <recording_id> ...   -> figs/small_test/end/<id>_{step,video}.jpg
set -euo pipefail
mkdir -p figs/small_test/end
for r in "$@"; do
  t=$(python -c "import csv; print(max(float(s['end_time']) for s in csv.DictReader(open('labels/small_test_step_times.csv')) if s['recording_id']=='$r'))")
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 data/captaincook4d/gopro_360p/$r.mp4)
  ffmpeg -v error -y -ss "$(python -c "print(max(0,$t-0.5))")" -i data/captaincook4d/gopro_360p/$r.mp4 -frames:v 1 figs/small_test/end/${r}_step.jpg
  ffmpeg -v error -y -ss "$(python -c "print(max(0,$d-1.5))")" -i data/captaincook4d/gopro_360p/$r.mp4 -frames:v 1 figs/small_test/end/${r}_video.jpg
  echo "$r step_end=$t video_end=$d"
done
