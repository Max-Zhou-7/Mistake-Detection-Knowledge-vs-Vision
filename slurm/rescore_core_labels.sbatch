#!/bin/bash
#SBATCH --job-name=rescore_core
#SBATCH --partition=short
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=02:00:00
#SBATCH --output=logs/%x_%j.log
# Rescore everything that uses only the core labels (what_happened, what_should_happen, required_rule /
# rule_first_level), once with the proposed labels (PROPOSED, a copy of the file before the review) and once with
# the reviewed ones (labels/mistake_tags.csv), so the two can be compared. No GPU: it re-reads saved answers.
#   sbatch slurm/rescore_core_labels.sbatch <proposed_labels.csv>
source slurm/env.sh  # before set -u (see env.sh)
set -euo pipefail
PROPOSED=$1
OUT=results/rescore_core_labels_${SLURM_JOB_ID}
mkdir -p "$OUT"
cp "$PROPOSED" "$OUT/labels_proposed.csv"
python scripts/validate_tags.py --fix-levels > "$OUT/validate.txt" || echo "validate_tags.py found problems, see $OUT/validate.txt"
cp labels/mistake_tags.csv "$OUT/labels_reviewed.csv"
git rev-parse HEAD > "$OUT/commit.txt"
W1=results/pinwheels_qwen3vl8b_w1_12239243
RUNS="$W1 results/pinwheels_qwen3vl8b_w2_12239244 results/pinwheels_qwen3vl8b_w3_12239245"
V3=results/ladder_v3_pinwheels_qwen3_14b_12250898
PERC=results/perception_pinwheels_qwen3vl8b_12244768
for L in proposed reviewed; do
  T=$OUT/labels_$L.csv
  # 1. what_happened x what_should_happen split (w1-w3, video and text_only), plus the rule-in-prompt groups
  python scripts/evaluate.py $RUNS --tags $T --csv $OUT/split_$L.csv > $OUT/split_$L.txt
  # 2. right-reason rate (needs judgments): w1 and ladder version 3
  python scripts/evaluate.py $W1 --tags $T --judgments $W1/judgments.jsonl --csv $OUT/rr_w1_$L.csv > $OUT/rr_w1_$L.txt
  python scripts/evaluate.py $V3 --tags $T --judgments $V3/judgments.jsonl --csv $OUT/rr_v3_$L.csv > $OUT/rr_v3_$L.txt
  # 3. perception 2x2 (w1), strict and lenient
  python scripts/perception_vs_detection.py --perception $PERC --detection $W1 --judgments $W1/judgments.jsonl \
      --tags $T --csv $OUT/2x2_strict_$L.csv > $OUT/2x2_strict_$L.txt
  python scripts/perception_vs_detection.py --perception $PERC --detection $W1 --judgments $W1/judgments.jsonl \
      --tags $T --lenient --csv $OUT/2x2_lenient_$L.csv > $OUT/2x2_lenient_$L.txt
done
echo "done: $OUT"
