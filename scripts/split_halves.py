"""Split a recipe's recordings into two halves by person (no cook in both halves), balanced on normal / erroneous.

Inputs (no error file): metadata/video_information.csv (recording_id, person_id) and
data_splits/recordings_data_split_normal.json (which recordings are normal).
- Every split of the recipe's persons into two non-empty groups is scored by
  |normal_1 - normal_2| + |erroneous_1 - erroneous_2|; each half must hold at least one normal recording.
- Among the lowest-scoring splits, one is picked with random.Random(seed).
- Half 1 (the one Method B learns from) is the side with more erroneous recordings; on a tie, picked with the same RNG.
Writes labels/small_test_split.csv (recording_id, recipe, activity_id, person_id, normal, half) and refuses to overwrite.

  python scripts/split_halves.py --activities 1:microwaveeggsandwich 20:sautedmushrooms 10:pinwheels --seed 0
"""
import argparse
import csv
import itertools
import json
import random
import sys
from pathlib import Path

ANN = Path("external/captaincook4d_annotations")
OUT = Path("labels/small_test_split.csv")


def split_one(recs, rng):
    """recs: list of (recording_id, person_id, normal). Returns {recording_id: half}."""
    persons = sorted({p for _, p, _ in recs})
    count = {p: [sum(1 for _, q, n in recs if q == p and n), sum(1 for _, q, n in recs if q == p and not n)]
             for p in persons}
    options = []
    for k in range(1, len(persons)):
        for g in itertools.combinations(persons, k):
            if persons[0] not in g:  # each split once
                continue
            a = [sum(count[p][i] for p in g) for i in (0, 1)]
            b = [sum(count[p][i] for p in persons if p not in g) for i in (0, 1)]
            if a[0] == 0 or b[0] == 0:
                continue
            options.append((abs(a[0] - b[0]) + abs(a[1] - b[1]), g, a, b))
    best = min(o[0] for o in options)
    ties = [o for o in options if o[0] == best]
    score, g, a, b = rng.choice(ties)
    other = tuple(p for p in persons if p not in g)
    if a[1] > b[1]:
        half1 = g
    elif b[1] > a[1]:
        half1 = other
    else:
        half1 = rng.choice([g, other])
    print(f"  {len(ties)} best split(s) with score {best}; half 1 persons {sorted(half1)}")
    return {r: 1 if p in half1 else 2 for r, p, _ in recs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--activities", nargs="+", required=True, help="activity_id:recipe")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    if OUT.exists():
        sys.exit(f"{OUT} exists; never overwritten")
    info = list(csv.DictReader(open(ANN / "metadata/video_information.csv")))
    normal = set(sum(json.load(open(ANN / "data_splits/recordings_data_split_normal.json")).values(), []))
    rng = random.Random(args.seed)
    rows = []
    for a in args.activities:
        act, recipe = a.split(":")
        recs = sorted((r["recording_id"], int(r["person_id"]), r["recording_id"] in normal) for r in info
                      if r["recording_id"].split("_")[0] == act)
        print(f"{recipe} (activity {act}): {len(recs)} recordings")
        half = split_one(recs, rng)
        for r, p, n in recs:
            rows.append({"recording_id": r, "recipe": recipe, "activity_id": act, "person_id": p,
                         "normal": "yes" if n else "no", "half": half[r]})
        for h in (1, 2):
            hs = [x for x in rows if x["recipe"] == recipe and x["half"] == h]
            print(f"  half {h}: {sum(x['normal'] == 'yes' for x in hs)} normal + "
                  f"{sum(x['normal'] == 'no' for x in hs)} erroneous: {' '.join(x['recording_id'] for x in hs)}")
    with open(OUT, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
