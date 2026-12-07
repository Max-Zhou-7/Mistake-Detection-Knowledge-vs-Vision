"""Pooled, method-hidden judgment sheet for the small test (docs/small_test.md).

Two folds (docs/small_test.md, "Two-fold version"):
  fold 1: half-2 recordings x (A + B learned from half 1, knowledge/<recipe>_conditions_b_fromhalf1.yaml)
  fold 2: half-1 recordings x (A + B learned from half 2, knowledge/<recipe>_conditions_b_fromhalf2.yaml)
A is knowledge/<recipe>_conditions.yaml. Per recipe the fold's A and B conditions are pooled, shuffled with
random.Random(seed) and renamed c01, c02, ... Writes:
- labels/small_test_condition_key_fold<f>.csv: recipe, cid, method, original_id, condition, when, good_enough (the
  key; not needed for judging).
- labels/small_test_judgments_fold<f>.csv: one row per (evaluated recording, cid), with the condition text, when and
  good_enough but no method, and empty judgment columns as in labels/subgoal_judgments.csv: clip_judgment,
  clip_uncertain_reason, resolved_judgment, resolved_uncertain_reason, resolved_by, evidence, status.
Refuses to overwrite either file.

  python scripts/small_test_judgment_sheet.py --fold 1 --seed 0
"""
import argparse
import csv
import random
import sys
from pathlib import Path

import yaml

RECIPES = ["microwaveeggsandwich", "sautedmushrooms"]
JUDGE = ["clip_judgment", "clip_uncertain_reason", "resolved_judgment", "resolved_uncertain_reason", "resolved_by",
         "evidence", "status"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fold", type=int, choices=[1, 2], required=True)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    KEY = Path(f"labels/small_test_condition_key_fold{a.fold}.csv")
    SHEET = Path(f"labels/small_test_judgments_fold{a.fold}.csv")
    learn, judged = {1: ("1", "2"), 2: ("2", "1")}[a.fold]
    for p in (KEY, SHEET):
        if p.exists():
            sys.exit(f"{p} exists; never overwritten")
    rng = random.Random(a.seed)
    split = list(csv.DictReader(open("labels/small_test_split.csv")))
    key, sheet = [], []
    for recipe in RECIPES:
        pool = []
        for method, path in (("A", f"knowledge/{recipe}_conditions.yaml"), ("B", f"knowledge/{recipe}_conditions_b_fromhalf{learn}.yaml")):
            for c in yaml.safe_load(open(path))["conditions"]:
                pool.append({"recipe": recipe, "method": method, "original_id": c["id"], "condition": c["condition"],
                             "when": c["when"], "good_enough": c["good_enough"]})
        rng.shuffle(pool)
        for i, c in enumerate(pool, 1):
            c["cid"] = f"c{i:02d}"
            key.append(c)
        recs = sorted((r["recording_id"] for r in split if r["recipe"] == recipe and r["half"] == judged),
                      key=lambda x: int(x.split("_")[1]))
        for rid in recs:
            for c in sorted(pool, key=lambda c: c["cid"]):
                sheet.append({"recording_id": rid, "recipe": recipe, "cid": c["cid"], "condition": c["condition"],
                              "when": c["when"], "good_enough": c["good_enough"], **{j: "" for j in JUDGE}})
    with open(KEY, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["recipe", "cid", "method", "original_id", "condition", "when", "good_enough"])
        w.writeheader()
        w.writerows(key)
    with open(SHEET, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sheet[0]))
        w.writeheader()
        w.writerows(sheet)
    print(f"{KEY}: {len(key)} conditions; {SHEET}: {len(sheet)} rows")


if __name__ == "__main__":
    main()
